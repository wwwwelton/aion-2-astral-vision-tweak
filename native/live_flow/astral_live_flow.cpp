// AstralLiveFlow.exe — Native low-latency out-of-process Windows Graphics Capture (WGC)
// click-through overlay for AION 2 (zero DLL injection into game Win64 folder).
//
// Performance design:
//   - Event-driven frame delivery (FrameArrived + MsgWaitForMultipleObjects, no Sleep(1) polling)
//   - Cached PID/HWND lookup (avoids per-frame CreateToolhelp32Snapshot kernel overhead)
//   - SetWindowPos only when client rect actually changes
//   - CopyResource fast path when capture size matches overlay backbuffer
//   - Low-latency DXGI flip-discard swap chain (MaxFrameLatency=1 + ALLOW_TEARING when supported)
//   - ABOVE_NORMAL_PRIORITY_CLASS + timeBeginPeriod(1) for tight frame pacing
//
// Modes:
//   AstralLiveFlow.exe --selftest
//   AstralLiveFlow.exe --probe-dlssnr <path-to-nvngx_dlssnr.dll>
//   AstralLiveFlow.exe [--process AION2.exe] [--dlssnr <path>] [--opacity 255] [--stats]

#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <dwmapi.h>
#include <d3d11.h>
#include <d3d12.h>
#include <dxgi1_4.h>
#include <dxgi1_5.h>
#include <dxgi1_6.h>
#include <timeapi.h>
#include <tlhelp32.h>
#include <winrt/base.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Graphics.h>
#include <winrt/Windows.Graphics.Capture.h>
#include <winrt/Windows.Graphics.DirectX.h>
#include <winrt/Windows.Graphics.DirectX.Direct3D11.h>
#include <windows.graphics.capture.interop.h>
#include <windows.graphics.directx.direct3d11.interop.h>

#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <cwchar>
#include <string>

namespace wgc = winrt::Windows::Graphics::Capture;
namespace wgd = winrt::Windows::Graphics::DirectX;
namespace wgdd = winrt::Windows::Graphics::DirectX::Direct3D11;

static std::atomic<bool> g_running{true};

static BOOL WINAPI ConsoleCtrlHandler(DWORD signal) {
    if (signal == CTRL_C_EVENT || signal == CTRL_BREAK_EVENT || signal == CTRL_CLOSE_EVENT) {
        g_running.store(false);
        return TRUE;
    }
    return FALSE;
}

static LRESULT CALLBACK OverlayWndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
        case WM_DESTROY:
            g_running.store(false);
            PostQuitMessage(0);
            return 0;
        case WM_ERASEBKGND:
            return 1;
        case WM_NCHITTEST:
            return HTTRANSPARENT;
        default:
            return DefWindowProcW(hwnd, msg, wp, lp);
    }
}

struct DlssNrProbe {
    bool loaded = false;
    bool has_init = false;
    bool has_create = false;
    bool has_evaluate = false;
    bool has_release = false;
    bool has_alloc_params = false;
    DWORD last_error = 0;
    HMODULE mod = nullptr;
};

static DlssNrProbe ProbeDlssNrModule(const std::wstring& path, bool keep_loaded) {
    DlssNrProbe res{};
    if (path.empty()) {
        return res;
    }
    HMODULE mod = LoadLibraryW(path.c_str());
    if (!mod) {
        res.last_error = GetLastError();
        return res;
    }
    res.loaded = true;
    res.has_init = GetProcAddress(mod, "NVSDK_NGX_D3D12_Init_Ext") != nullptr
                   || GetProcAddress(mod, "NVSDK_NGX_D3D12_Init") != nullptr;
    res.has_create = GetProcAddress(mod, "NVSDK_NGX_D3D12_CreateFeature") != nullptr;
    res.has_evaluate = GetProcAddress(mod, "NVSDK_NGX_D3D12_EvaluateFeature") != nullptr;
    res.has_release = GetProcAddress(mod, "NVSDK_NGX_D3D12_ReleaseFeature") != nullptr;
    res.has_alloc_params = GetProcAddress(mod, "NVSDK_NGX_D3D12_AllocateParameters") != nullptr;
    if (keep_loaded) {
        res.mod = mod;
    } else {
        FreeLibrary(mod);
    }
    return res;
}

static bool EqualsCaseInsensitive(const wchar_t* a, const wchar_t* b) {
    return _wcsicmp(a, b) == 0;
}

static DWORD FindPidByName(const std::wstring& exe_name) {
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snap == INVALID_HANDLE_VALUE) {
        return 0;
    }
    PROCESSENTRY32W entry{};
    entry.dwSize = sizeof(entry);
    DWORD found = 0;
    if (Process32FirstW(snap, &entry)) {
        do {
            if (EqualsCaseInsensitive(entry.szExeFile, exe_name.c_str())) {
                found = entry.th32ProcessID;
                break;
            }
        } while (Process32NextW(snap, &entry));
    }
    CloseHandle(snap);
    return found;
}

struct WindowSearch {
    DWORD pid = 0;
    HWND hwnd = nullptr;
    long best_area = 0;
};

static BOOL CALLBACK EnumWindowsProc(HWND hwnd, LPARAM lp) {
    auto* ctx = reinterpret_cast<WindowSearch*>(lp);
    DWORD wpid = 0;
    GetWindowThreadProcessId(hwnd, &wpid);
    if (wpid != ctx->pid) {
        return TRUE;
    }
    if (!IsWindowVisible(hwnd) || IsIconic(hwnd)) {
        return TRUE;
    }
    RECT rc{};
    if (!GetClientRect(hwnd, &rc)) {
        return TRUE;
    }
    long w = rc.right - rc.left;
    long h = rc.bottom - rc.top;
    long area = w * h;
    if (w >= 320 && h >= 200 && area > ctx->best_area) {
        ctx->best_area = area;
        ctx->hwnd = hwnd;
    }
    return TRUE;
}

static HWND FindMainWindowForPid(DWORD pid) {
    WindowSearch ctx{pid, nullptr, 0};
    EnumWindows(EnumWindowsProc, reinterpret_cast<LPARAM>(&ctx));
    return ctx.hwnd;
}

static bool GetClientScreenRect(HWND hwnd, RECT* out) {
    RECT rc{};
    if (!GetClientRect(hwnd, &rc)) {
        return false;
    }
    POINT tl{rc.left, rc.top};
    POINT br{rc.right, rc.bottom};
    if (!ClientToScreen(hwnd, &tl) || !ClientToScreen(hwnd, &br)) {
        return false;
    }
    out->left = tl.x;
    out->top = tl.y;
    out->right = br.x;
    out->bottom = br.y;
    return (out->right - out->left) > 0 && (out->bottom - out->top) > 0;
}

static bool RectsEqual(const RECT& a, const RECT& b) {
    return a.left == b.left && a.top == b.top && a.right == b.right && a.bottom == b.bottom;
}

static bool SupportsAllowTearing(IDXGIFactory2* factory) {
    winrt::com_ptr<IDXGIFactory5> f5;
    if (!factory || FAILED(factory->QueryInterface(IID_PPV_ARGS(f5.put())))) {
        return false;
    }
    BOOL allow = FALSE;
    return SUCCEEDED(f5->CheckFeatureSupport(DXGI_FEATURE_PRESENT_ALLOW_TEARING, &allow, sizeof(allow))) && allow;
}

static winrt::com_ptr<ID3D11Device> CreateD3D11Device(winrt::com_ptr<ID3D11DeviceContext>& ctx) {
    UINT flags = D3D11_CREATE_DEVICE_BGRA_SUPPORT;
    D3D_FEATURE_LEVEL levels[] = {D3D_FEATURE_LEVEL_11_1, D3D_FEATURE_LEVEL_11_0};
    winrt::com_ptr<ID3D11Device> dev;
    D3D_FEATURE_LEVEL chosen{};
    HRESULT hr = D3D11CreateDevice(
        nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, flags,
        levels, ARRAYSIZE(levels), D3D11_SDK_VERSION,
        dev.put(), &chosen, ctx.put()
    );
    if (FAILED(hr)) {
        return nullptr;
    }
    winrt::com_ptr<IDXGIDevice1> dxgi1;
    if (SUCCEEDED(dev->QueryInterface(IID_PPV_ARGS(dxgi1.put())))) {
        dxgi1->SetMaximumFrameLatency(1);
    }
    return dev;
}

static wgdd::IDirect3DDevice CreateWinRTD3DDevice(ID3D11Device* d3d_dev) {
    winrt::com_ptr<IDXGIDevice> dxgi_dev;
    if (FAILED(d3d_dev->QueryInterface(IID_PPV_ARGS(dxgi_dev.put())))) {
        return nullptr;
    }
    winrt::com_ptr<::IInspectable> inspectable;
    if (FAILED(CreateDirect3D11DeviceFromDXGIDevice(dxgi_dev.get(), inspectable.put()))) {
        return nullptr;
    }
    return inspectable.as<wgdd::IDirect3DDevice>();
}

static wgc::GraphicsCaptureItem CreateCaptureItemForWindow(HWND hwnd) {
    auto interop = winrt::get_activation_factory<wgc::GraphicsCaptureItem, IGraphicsCaptureItemInterop>();
    wgc::GraphicsCaptureItem item{nullptr};
    winrt::check_hresult(interop->CreateForWindow(
        hwnd, winrt::guid_of<wgc::GraphicsCaptureItem>(), winrt::put_abi(item)
    ));
    return item;
}

static winrt::com_ptr<ID3D11Texture2D> SurfaceToTexture(wgdd::IDirect3DSurface const& surface) {
    auto access = surface.as<Windows::Graphics::DirectX::Direct3D11::IDirect3DDxgiInterfaceAccess>();
    winrt::com_ptr<ID3D11Texture2D> tex;
    if (FAILED(access->GetInterface(IID_PPV_ARGS(tex.put())))) {
        return nullptr;
    }
    return tex;
}

static int RunSelftest() {
    winrt::init_apartment(winrt::apartment_type::single_threaded);
    bool wgc_ok = wgc::GraphicsCaptureSession::IsSupported();
    winrt::com_ptr<ID3D11DeviceContext> ctx;
    auto d3d11 = CreateD3D11Device(ctx);
    winrt::com_ptr<ID3D12Device> d3d12;
    bool d3d12_ok = SUCCEEDED(D3D12CreateDevice(nullptr, D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(d3d12.put())));
    bool tearing = false;
    if (d3d11) {
        winrt::com_ptr<IDXGIDevice> dxgi_dev;
        winrt::com_ptr<IDXGIAdapter> adapter;
        winrt::com_ptr<IDXGIFactory2> factory;
        if (SUCCEEDED(d3d11->QueryInterface(IID_PPV_ARGS(dxgi_dev.put())))
            && SUCCEEDED(dxgi_dev->GetAdapter(adapter.put()))
            && SUCCEEDED(adapter->GetParent(IID_PPV_ARGS(factory.put())))) {
            tearing = SupportsAllowTearing(factory.get());
        }
    }
    std::printf(
        "{\"ok\":%s,\"wgc_supported\":%s,\"d3d11\":%s,\"d3d12\":%s,\"allow_tearing\":%s,\"event_driven\":true}\n",
        (wgc_ok && d3d11 && d3d12_ok) ? "true" : "false",
        wgc_ok ? "true" : "false",
        d3d11 ? "true" : "false",
        d3d12_ok ? "true" : "false",
        tearing ? "true" : "false"
    );
    std::fflush(stdout);
    return (wgc_ok && d3d11 && d3d12_ok) ? 0 : 1;
}

static int RunProbe(const std::wstring& path) {
    DlssNrProbe p = ProbeDlssNrModule(path, false);
    std::printf(
        "{\"loaded\":%s,\"has_init\":%s,\"has_create\":%s,\"has_evaluate\":%s,"
        "\"has_release\":%s,\"has_alloc_params\":%s,\"last_error\":%lu}\n",
        p.loaded ? "true" : "false",
        p.has_init ? "true" : "false",
        p.has_create ? "true" : "false",
        p.has_evaluate ? "true" : "false",
        p.has_release ? "true" : "false",
        p.has_alloc_params ? "true" : "false",
        static_cast<unsigned long>(p.last_error)
    );
    std::fflush(stdout);
    return p.loaded ? 0 : 2;
}

int wmain(int argc, wchar_t** argv) {
    std::wstring target_process = L"AION2.exe";
    std::wstring dlssnr_path;
    BYTE opacity = 255;
    bool print_stats = false;

    for (int i = 1; i < argc; ++i) {
        if (EqualsCaseInsensitive(argv[i], L"--selftest")) {
            return RunSelftest();
        }
        if (EqualsCaseInsensitive(argv[i], L"--probe-dlssnr") && i + 1 < argc) {
            return RunProbe(argv[++i]);
        }
        if (EqualsCaseInsensitive(argv[i], L"--process") && i + 1 < argc) {
            target_process = argv[++i];
        } else if (EqualsCaseInsensitive(argv[i], L"--dlssnr") && i + 1 < argc) {
            dlssnr_path = argv[++i];
        } else if (EqualsCaseInsensitive(argv[i], L"--opacity") && i + 1 < argc) {
            int val = _wtoi(argv[++i]);
            opacity = static_cast<BYTE>(val < 16 ? 16 : (val > 255 ? 255 : val));
        } else if (EqualsCaseInsensitive(argv[i], L"--stats")) {
            print_stats = true;
        }
    }

    SetConsoleCtrlHandler(ConsoleCtrlHandler, TRUE);
    SetPriorityClass(GetCurrentProcess(), ABOVE_NORMAL_PRIORITY_CLASS);
    timeBeginPeriod(1);
    winrt::init_apartment(winrt::apartment_type::single_threaded);

    if (!wgc::GraphicsCaptureSession::IsSupported()) {
        std::fprintf(stderr, "Windows Graphics Capture (WGC) nao suportado neste Windows.\n");
        timeEndPeriod(1);
        return 1;
    }

    DlssNrProbe nr_probe = ProbeDlssNrModule(dlssnr_path, true);
    if (!dlssnr_path.empty()) {
        if (nr_probe.loaded) {
            std::printf("DLSS-NR carregado: init=%d create=%d eval=%d rel=%d\n",
                        nr_probe.has_init, nr_probe.has_create, nr_probe.has_evaluate, nr_probe.has_release);
        } else {
            std::fprintf(stderr, "Aviso: falha ao carregar nvngx_dlssnr.dll (erro %lu); seguindo em passthrough WGC.\n",
                         static_cast<unsigned long>(nr_probe.last_error));
        }
        std::fflush(stdout);
    }

    winrt::com_ptr<ID3D11DeviceContext> d3d_ctx;
    auto d3d_dev = CreateD3D11Device(d3d_ctx);
    auto winrt_dev = d3d_dev ? CreateWinRTD3DDevice(d3d_dev.get()) : nullptr;
    if (!d3d_dev || !winrt_dev) {
        std::fprintf(stderr, "Falha ao criar dispositivo D3D11/WinRT.\n");
        if (nr_probe.mod) FreeLibrary(nr_probe.mod);
        timeEndPeriod(1);
        return 1;
    }

    winrt::com_ptr<IDXGIDevice> dxgi_dev;
    winrt::com_ptr<IDXGIAdapter> adapter;
    winrt::com_ptr<IDXGIFactory2> factory;
    d3d_dev->QueryInterface(IID_PPV_ARGS(dxgi_dev.put()));
    dxgi_dev->GetAdapter(adapter.put());
    adapter->GetParent(IID_PPV_ARGS(factory.put()));
    const bool allow_tearing = SupportsAllowTearing(factory.get());

    const wchar_t* cls_name = L"AstralLiveFlowOverlayWindow";
    WNDCLASSEXW wc{};
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = OverlayWndProc;
    wc.hInstance = GetModuleHandleW(nullptr);
    wc.lpszClassName = cls_name;
    RegisterClassExW(&wc);

    HANDLE frame_event = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    winrt::event_token frame_token{};
    bool has_token = false;

    HWND overlay = nullptr;
    HWND target_hwnd = nullptr;
    DWORD cached_pid = 0;
    ULONGLONG last_pid_scan = 0;
    RECT last_rect{};
    bool last_focused = false;
    winrt::com_ptr<IDXGISwapChain1> swapchain;
    winrt::com_ptr<ID3D11Texture2D> backbuffer;
    wgc::Direct3D11CaptureFramePool frame_pool{nullptr};
    wgc::GraphicsCaptureSession session{nullptr};
    UINT cur_w = 0, cur_h = 0;

    LARGE_INTEGER qpc_freq{}, stat_start{};
    QueryPerformanceFrequency(&qpc_freq);
    QueryPerformanceCounter(&stat_start);
    unsigned long long presented_frames = 0;

    auto cleanup_capture = [&]() {
        if (has_token && frame_pool) {
            frame_pool.FrameArrived(frame_token);
            has_token = false;
        }
        if (session) {
            session.Close();
            session = nullptr;
        }
        if (frame_pool) {
            frame_pool.Close();
            frame_pool = nullptr;
        }
        backbuffer = nullptr;
        swapchain = nullptr;
        if (overlay) {
            DestroyWindow(overlay);
            overlay = nullptr;
        }
        target_hwnd = nullptr;
        cur_w = cur_h = 0;
        last_rect = RECT{};
        last_focused = false;
    };

    std::printf("AstralLiveFlow low-latency ativo (tearing=%d): aguardando %ls...\n",
                allow_tearing ? 1 : 0, target_process.c_str());
    std::fflush(stdout);

    while (g_running.load()) {
        MSG msg{};
        while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE)) {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }

        const ULONGLONG now = GetTickCount64();
        if (!target_hwnd || !IsWindow(target_hwnd) || !IsWindowVisible(target_hwnd) || IsIconic(target_hwnd)) {
            if (!cached_pid || (now - last_pid_scan) >= 1000) {
                cached_pid = FindPidByName(target_process);
                last_pid_scan = now;
            }
            HWND candidate = cached_pid ? FindMainWindowForPid(cached_pid) : nullptr;
            if (!candidate) {
                if (target_hwnd) {
                    cleanup_capture();
                    cached_pid = 0;
                }
                MsgWaitForMultipleObjects(0, nullptr, FALSE, 200, QS_ALLINPUT);
                continue;
            }
            target_hwnd = candidate;
            last_rect = RECT{};
        }

        RECT game_rc{};
        if (!GetClientScreenRect(target_hwnd, &game_rc)) {
            MsgWaitForMultipleObjects(0, nullptr, FALSE, 100, QS_ALLINPUT);
            continue;
        }
        UINT w = static_cast<UINT>(game_rc.right - game_rc.left);
        UINT h = static_cast<UINT>(game_rc.bottom - game_rc.top);

        if (!overlay || w != cur_w || h != cur_h) {
            HWND kept_hwnd = target_hwnd;
            cleanup_capture();
            target_hwnd = kept_hwnd;
            cur_w = w;
            cur_h = h;
            last_rect = game_rc;

            DWORD ex_style = WS_EX_TOPMOST | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW;
            overlay = CreateWindowExW(
                ex_style, cls_name, L"Astral Live Flow Overlay",
                WS_POPUP, game_rc.left, game_rc.top, static_cast<int>(w), static_cast<int>(h),
                nullptr, nullptr, GetModuleHandleW(nullptr), nullptr
            );
            if (!overlay) {
                MsgWaitForMultipleObjects(0, nullptr, FALSE, 250, QS_ALLINPUT);
                continue;
            }
            SetWindowDisplayAffinity(overlay, WDA_EXCLUDEFROMCAPTURE);
            SetLayeredWindowAttributes(overlay, 0, opacity, LWA_ALPHA);

            DXGI_SWAP_CHAIN_DESC1 sc_desc{};
            sc_desc.Width = w;
            sc_desc.Height = h;
            sc_desc.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
            sc_desc.SampleDesc.Count = 1;
            sc_desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
            sc_desc.BufferCount = 2;
            sc_desc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
            sc_desc.AlphaMode = DXGI_ALPHA_MODE_IGNORE;
            sc_desc.Flags = allow_tearing ? DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING : 0;

            if (FAILED(factory->CreateSwapChainForHwnd(d3d_dev.get(), overlay, &sc_desc, nullptr, nullptr, swapchain.put()))) {
                cleanup_capture();
                MsgWaitForMultipleObjects(0, nullptr, FALSE, 250, QS_ALLINPUT);
                continue;
            }
            swapchain->GetBuffer(0, IID_PPV_ARGS(backbuffer.put()));

            try {
                auto item = CreateCaptureItemForWindow(target_hwnd);
                frame_pool = wgc::Direct3D11CaptureFramePool::CreateFreeThreaded(
                    winrt_dev, wgd::DirectXPixelFormat::B8G8R8A8UIntNormalized, 2, item.Size()
                );
                frame_token = frame_pool.FrameArrived([frame_event](auto const&, auto const&) {
                    SetEvent(frame_event);
                });
                has_token = true;
                session = frame_pool.CreateCaptureSession(item);
                session.IsCursorCaptureEnabled(false);
                session.StartCapture();
                std::printf("Captura WGC low-latency iniciada (%ux%u, tearing=%d).\n",
                            w, h, allow_tearing ? 1 : 0);
                std::fflush(stdout);
            } catch (winrt::hresult_error const& err) {
                std::fprintf(stderr, "Erro ao iniciar WGC: 0x%08X\n", static_cast<unsigned int>(err.code()));
                cleanup_capture();
                MsgWaitForMultipleObjects(0, nullptr, FALSE, 500, QS_ALLINPUT);
                continue;
            }
        } else if (!RectsEqual(game_rc, last_rect)) {
            last_rect = game_rc;
            SetWindowPos(overlay, HWND_TOPMOST, game_rc.left, game_rc.top,
                         static_cast<int>(w), static_cast<int>(h),
                         SWP_NOACTIVATE | SWP_NOSIZE);
        }

        const bool focused = (GetForegroundWindow() == target_hwnd);
        if (focused != last_focused && overlay) {
            last_focused = focused;
            ShowWindow(overlay, focused ? SW_SHOWNOACTIVATE : SW_HIDE);
        }

        if (!focused || !frame_pool) {
            MsgWaitForMultipleObjects(0, nullptr, FALSE, 32, QS_ALLINPUT);
            continue;
        }

        // Wait immediately for WGC FrameArrived or window messages (0% polling waste)
        MsgWaitForMultipleObjects(1, &frame_event, FALSE, 16, QS_ALLINPUT);

        // Drain queued frames and present only the newest frame (minimizes latency!)
        wgc::Direct3D11CaptureFrame latest{nullptr};
        while (auto f = frame_pool.TryGetNextFrame()) {
            if (latest) {
                latest.Close();
            }
            latest = f;
        }
        if (latest) {
            auto tex = SurfaceToTexture(latest.Surface());
            if (tex && backbuffer) {
                D3D11_TEXTURE2D_DESC src_desc{};
                tex->GetDesc(&src_desc);
                if (src_desc.Width == cur_w && src_desc.Height == cur_h) {
                    d3d_ctx->CopyResource(backbuffer.get(), tex.get());
                } else {
                    D3D11_BOX box{0, 0, 0, std::min(src_desc.Width, cur_w), std::min(src_desc.Height, cur_h), 1};
                    d3d_ctx->CopySubresourceRegion(backbuffer.get(), 0, 0, 0, 0, tex.get(), 0, &box);
                }
                const UINT present_flags = allow_tearing ? DXGI_PRESENT_ALLOW_TEARING : 0;
                swapchain->Present(0, present_flags);
                ++presented_frames;
            }
            latest.Close();
        }

        if (print_stats && presented_frames > 0) {
            LARGE_INTEGER now_qpc{};
            QueryPerformanceCounter(&now_qpc);
            double elapsed = static_cast<double>(now_qpc.QuadPart - stat_start.QuadPart) / static_cast<double>(qpc_freq.QuadPart);
            if (elapsed >= 1.0) {
                double fps = static_cast<double>(presented_frames) / elapsed;
                std::printf("{\"fps\":%.1f,\"frame_ms\":%.2f}\n", fps, 1000.0 / (fps > 0.01 ? fps : 1.0));
                std::fflush(stdout);
                presented_frames = 0;
                stat_start = now_qpc;
            }
        }
    }

    cleanup_capture();
    if (frame_event) {
        CloseHandle(frame_event);
    }
    if (nr_probe.mod) {
        FreeLibrary(nr_probe.mod);
    }
    timeEndPeriod(1);
    std::printf("AstralLiveFlow encerrado.\n");
    return 0;
}
