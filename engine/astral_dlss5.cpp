// Astral Vision: motor do "DLSS 5 ao vivo".
//
// Carregado dentro do AstralVision.exe. Captura a janela do jogo por fora (Windows Graphics Capture),
// roda o modelo DLSS-NR da NVIDIA em cada quadro e mostra o resultado em uma janela acima do jogo, que
// deixa mouse e teclado passarem. Nada é gravado na pasta do jogo e nada é carregado dentro dele.
//
// O arquivo se chama astral_nvngx.dll porque o runtime da NVIDIA só atende chamadas vindas de um módulo
// cujo caminho contém "nvngx.dll". A janela não é escondida de capturas de tela nem do anticheat.
//
// atalho: só SDR (HDR chega convertido pelo Windows); trocar a captura e a saída para 16 bits se for preciso.

#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <objbase.h>
#include <unknwn.h>
#include <dwmapi.h>
#include <psapi.h>
#include <d3d11_4.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <dcomp.h>
#include <d3dcompiler.h>
#include <windows.graphics.capture.interop.h>
#include <windows.graphics.directx.direct3d11.interop.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Graphics.Capture.h>
#include <winrt/Windows.Graphics.DirectX.Direct3D11.h>

#include <algorithm>
#include <chrono>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include <memory>
#include <mutex>
#include <atomic>
#include <string>
#include <unordered_map>
#include <vector>

extern "C" IMAGE_DOS_HEADER __ImageBase;

namespace {

using winrt::com_ptr;
namespace wgc = winrt::Windows::Graphics::Capture;
namespace wgd = winrt::Windows::Graphics::DirectX;

// ------------------------------------------------------------------------------------------------
// Estado lido pelo Python (dlss5_live.py espelha esta estrutura campo a campo)
// ------------------------------------------------------------------------------------------------
struct AvStatus {
    int32_t state;
    int32_t stage;
    uint32_t code;
    uint32_t width, height;
    uint32_t model_width, model_height;
    uint32_t frames;
    float fps;
    float frame_ms;
};
enum State { kStopped, kStarting, kRunning, kWaiting, kFailed, kGameClosed };
enum Stage { kNoStage, kAdapter, kDevice, kRuntime, kNgxInit, kNgxCreate, kCapture, kOverlay, kNgxEvaluate, kGpuLost, kInternal };

std::mutex g_status_mu;
AvStatus g_status{};
FILE* g_log = nullptr;

void Log(const char* format, ...) {
    if (!g_log) return;
    SYSTEMTIME t;
    GetLocalTime(&t);
    fprintf(g_log, "%02u:%02u:%02u.%03u ", t.wHour, t.wMinute, t.wSecond, t.wMilliseconds);
    va_list args;
    va_start(args, format);
    vfprintf(g_log, format, args);
    va_end(args);
    fputc('\n', g_log);
    fflush(g_log);
}

void SetState(int state) {
    std::lock_guard<std::mutex> lock(g_status_mu);
    g_status.state = state;
}

bool Fail(int stage, uint32_t code, const char* what) {
    Log("FALHA na etapa %d (%s): 0x%08X", stage, what, code);
    std::lock_guard<std::mutex> lock(g_status_mu);
    g_status.state = kFailed;
    g_status.stage = stage;
    g_status.code = code;
    return false;
}

// ------------------------------------------------------------------------------------------------
// Interface binária do runtime NGX (nvngx_dlssnr.dll)
// ------------------------------------------------------------------------------------------------
using NgxResult = unsigned int;
constexpr NgxResult kNgxUnsupportedParameter = 0xBAD00010;
constexpr NgxResult kNgxCrashed = 0xBADFFFFF;
constexpr int kNgxApiVersion = 0x15;
constexpr int kNgxNeuralFeature = 18;
constexpr int kNgxSuperResolution = 1;  // DLSS 4.5 (nvngx_dlss.dll)
inline bool NgxOk(NgxResult result) { return (result & 0xFFF00000) != 0xBAD00000; }

struct NgxHandle;

// O runtime chama este objeto pela tabela virtual: a ordem das declarações precisa ser exatamente esta
// e o arquivo precisa ser compilado com o MSVC, que foi o compilador do runtime.
struct NgxParameter {
    virtual void Set(const char* name, unsigned long long value) = 0;
    virtual void Set(const char* name, float value) = 0;
    virtual void Set(const char* name, double value) = 0;
    virtual void Set(const char* name, unsigned int value) = 0;
    virtual void Set(const char* name, int value) = 0;
    virtual void Set(const char* name, ID3D11Resource* value) = 0;
    virtual void Set(const char* name, ID3D12Resource* value) = 0;
    virtual void Set(const char* name, void* value) = 0;
    virtual NgxResult Get(const char* name, unsigned long long* value) const = 0;
    virtual NgxResult Get(const char* name, float* value) const = 0;
    virtual NgxResult Get(const char* name, double* value) const = 0;
    virtual NgxResult Get(const char* name, unsigned int* value) const = 0;
    virtual NgxResult Get(const char* name, int* value) const = 0;
    virtual NgxResult Get(const char* name, ID3D11Resource** value) const = 0;
    virtual NgxResult Get(const char* name, ID3D12Resource** value) const = 0;
    virtual NgxResult Get(const char* name, void** value) const = 0;
    virtual void Reset() = 0;
};

class Params final : public NgxParameter {
    struct Value {
        bool pointer;
        double number;
        void* address;
    };
    mutable std::mutex mu_;
    std::unordered_map<std::string, Value> values_;

    void Put(const char* name, double number, void* address, bool pointer) {
        if (!name) return;
        std::lock_guard<std::mutex> lock(mu_);
        values_[name] = Value{pointer, number, address};
    }
    template <typename T>
    NgxResult Number(const char* name, T* out) const {
        std::lock_guard<std::mutex> lock(mu_);
        auto found = name ? values_.find(name) : values_.end();
        if (found == values_.end() || found->second.pointer || !out) return kNgxUnsupportedParameter;
        *out = static_cast<T>(found->second.number);
        return 1;
    }
    template <typename T>
    NgxResult Pointer(const char* name, T** out) const {
        std::lock_guard<std::mutex> lock(mu_);
        auto found = name ? values_.find(name) : values_.end();
        if (found == values_.end() || !found->second.pointer || !out) return kNgxUnsupportedParameter;
        *out = static_cast<T*>(found->second.address);
        return 1;
    }

public:
    void Set(const char* name, unsigned long long value) override { Put(name, static_cast<double>(value), nullptr, false); }
    void Set(const char* name, float value) override { Put(name, value, nullptr, false); }
    void Set(const char* name, double value) override { Put(name, value, nullptr, false); }
    void Set(const char* name, unsigned int value) override { Put(name, value, nullptr, false); }
    void Set(const char* name, int value) override { Put(name, value, nullptr, false); }
    void Set(const char* name, ID3D11Resource*) override { Put(name, 0, nullptr, true); }
    void Set(const char* name, ID3D12Resource* value) override { Put(name, 0, value, true); }
    void Set(const char* name, void* value) override { Put(name, 0, value, true); }
    NgxResult Get(const char* name, unsigned long long* value) const override { return Number(name, value); }
    NgxResult Get(const char* name, float* value) const override { return Number(name, value); }
    NgxResult Get(const char* name, double* value) const override { return Number(name, value); }
    NgxResult Get(const char* name, unsigned int* value) const override { return Number(name, value); }
    NgxResult Get(const char* name, int* value) const override { return Number(name, value); }
    NgxResult Get(const char*, ID3D11Resource**) const override { return kNgxUnsupportedParameter; }
    NgxResult Get(const char* name, ID3D12Resource** value) const override { return Pointer(name, value); }
    NgxResult Get(const char* name, void** value) const override { return Pointer(name, value); }
    void Reset() override {
        std::lock_guard<std::mutex> lock(mu_);
        values_.clear();
    }
};

struct Ngx {
    HMODULE dll = nullptr;
    NgxResult(__cdecl* init)(unsigned long long, const wchar_t*, ID3D12Device*, int, const NgxParameter*) = nullptr;
    NgxResult(__cdecl* create)(ID3D12GraphicsCommandList*, int, NgxParameter*, NgxHandle**) = nullptr;
    NgxResult(__cdecl* evaluate)(ID3D12GraphicsCommandList*, const NgxHandle*, const NgxParameter*, void*) = nullptr;
    NgxResult(__cdecl* release)(NgxHandle*) = nullptr;
    NgxResult(__cdecl* shutdown)(ID3D12Device*) = nullptr;
};

// O runtime confere de qual módulo veio a chamada pelo endereço de retorno. Cada chamada fica em uma
// função própria, sem "tail call", e uma falha dentro do runtime vira código de erro em vez de derrubar
// o Astral.
DWORD g_ngx_exception = 0;

__declspec(noinline) NgxResult CallInit(const Ngx& ngx, const wchar_t* data_dir, ID3D12Device* device, const NgxParameter* params) {
    volatile NgxResult result = kNgxCrashed;
    __try {
        result = ngx.init(0x1000000ULL, data_dir, device, kNgxApiVersion, params);
    } __except (g_ngx_exception = GetExceptionCode(), EXCEPTION_EXECUTE_HANDLER) {
        result = kNgxCrashed;
    }
    return result;
}

__declspec(noinline) NgxResult CallCreate(const Ngx& ngx, int feature_id, ID3D12GraphicsCommandList* list, NgxParameter* params, NgxHandle** handle) {
    volatile NgxResult result = kNgxCrashed;
    __try {
        result = ngx.create(list, feature_id, params, handle);
    } __except (g_ngx_exception = GetExceptionCode(), EXCEPTION_EXECUTE_HANDLER) {
        result = kNgxCrashed;
    }
    return result;
}

__declspec(noinline) NgxResult CallEvaluate(const Ngx& ngx, ID3D12GraphicsCommandList* list, const NgxHandle* handle, const NgxParameter* params) {
    volatile NgxResult result = kNgxCrashed;
    __try {
        result = ngx.evaluate(list, handle, params, nullptr);
    } __except (g_ngx_exception = GetExceptionCode(), EXCEPTION_EXECUTE_HANDLER) {
        result = kNgxCrashed;
    }
    return result;
}

__declspec(noinline) NgxResult CallRelease(const Ngx& ngx, NgxHandle* handle) {
    volatile NgxResult result = kNgxCrashed;
    __try {
        result = ngx.release(handle);
    } __except (g_ngx_exception = GetExceptionCode(), EXCEPTION_EXECUTE_HANDLER) {
        result = kNgxCrashed;
    }
    return result;
}

__declspec(noinline) NgxResult CallShutdown(const Ngx& ngx, ID3D12Device* device) {
    volatile NgxResult result = kNgxCrashed;
    __try {
        result = ngx.shutdown(device);
    } __except (g_ngx_exception = GetExceptionCode(), EXCEPTION_EXECUTE_HANDLER) {
        result = kNgxCrashed;
    }
    return result;
}

// ------------------------------------------------------------------------------------------------
// Shaders
// ------------------------------------------------------------------------------------------------
const char kShaders[] = R"hlsl(
Texture2D<float4> T0 : register(t0);
Texture2D<float4> T1 : register(t1);
Texture2D<float4> T2 : register(t2);
Texture2D<float4> T3 : register(t3);
RWTexture2D<float4> U0 : register(u0);
SamplerState Lin : register(s0);
SamplerState Pt : register(s1);
cbuffer C : register(b0) { float4 A; int4 B; };

// Captura -> entrada do modelo. A.xy = 1 / tamanho do destino.
[numthreads(8, 8, 1)] void Prepare(uint3 id : SV_DispatchThreadID) {
    U0[id.xy] = float4(T0.SampleLevel(Lin, (id.xy + 0.5) * A.xy, 0).rgb, 1);
}

[numthreads(8, 8, 1)] void Zero(uint3 id : SV_DispatchThreadID) {
    U0[id.xy] = 0;
}

// Luma reduzida da entrada do modelo (nível 0 da pirâmide). A.xy = 1 / tamanho do destino.
[numthreads(8, 8, 1)] void Luma(uint3 id : SV_DispatchThreadID) {
    float2 uv = (id.xy + 0.5) * A.xy;
    float3 sum = 0;
    for (int j = -1; j <= 1; j += 2)
        for (int i = -1; i <= 1; i += 2)
            sum += T0.SampleLevel(Lin, uv + float2(i, j) * 0.25 * A.xy, 0).rgb;
    U0[id.xy] = dot(sum * 0.25, float3(0.299, 0.587, 0.114));
}

// Metade do nível anterior. A.xy = 1 / tamanho do destino.
[numthreads(8, 8, 1)] void Down(uint3 id : SV_DispatchThreadID) {
    U0[id.xy] = T0.SampleLevel(Lin, (id.xy + 0.5) * A.xy, 0).r;
}

// No nível mais grosso: .r = diferença média entre o quadro atual e o anterior (acusa corte de cena),
// .g = brilho médio do quadro atual (acusa captura preta). B.xy = tamanho do nível.
[numthreads(1, 1, 1)] void Diff(uint3 id : SV_DispatchThreadID) {
    float change = 0, light = 0;
    [loop] for (int y = 0; y < B.y; y++)
        [loop] for (int x = 0; x < B.x; x++) {
            float now = T0.Load(int3(x, y, 0)).r;
            change += abs(now - T1.Load(int3(x, y, 0)).r);
            light += now;
        }
    U0[uint2(0, 0)] = float4(change, light, 0, 0) / (B.x * B.y);
}

// Custo de casar o ponto p do quadro atual (T0) com p + v do anterior (T1): 9 amostras em 5x5.
// A.xy = 1 / tamanho do nível.
float Cost(float2 p, float2 v) {
    float sum = 0;
    for (int j = -1; j <= 1; j++)
        for (int i = -1; i <= 1; i++) {
            float2 q = p + float2(i, j) * 2;
            sum += abs(T0.SampleLevel(Pt, q * A.xy, 0).r - T1.SampleLevel(Lin, (q + v) * A.xy, 0).r);
        }
    return sum / 9;
}

// Nível mais grosso: busca completa em +-B.z texels. A.z = vantagem de "parado", A.w = custo por texel.
[numthreads(8, 8, 1)] void Search(uint3 id : SV_DispatchThreadID) {
    float2 p = id.xy + 0.5;
    float best = Cost(p, 0) - A.z;
    float2 mv = 0;
    [loop] for (int y = -B.z; y <= B.z; y++)
        [loop] for (int x = -B.z; x <= B.z; x++) {
            float cost = Cost(p, float2(x, y)) + A.w * (abs(x) + abs(y));
            if (cost < best) { best = cost; mv = float2(x, y); }
        }
    U0[id.xy] = float4(mv, 0, 0);
}

// Níveis mais finos: parte do vetor do pai (T2) e dos vizinhos dele, depois ajusta em +-1 texel.
// B.xy = tamanho do pai, B.z = 1 no nível 0, que também ajusta em fração de texel.
[numthreads(8, 8, 1)] void Refine(uint3 id : SV_DispatchThreadID) {
    static const int2 kNear[5] = { int2(0, 0), int2(1, 0), int2(-1, 0), int2(0, 1), int2(0, -1) };
    float2 p = id.xy + 0.5;
    int2 parent = id.xy / 2;
    float best = Cost(p, 0) - A.z;
    float2 mv = 0;
    for (int k = 0; k < 5; k++) {
        float2 v = T2.Load(int3(clamp(parent + kNear[k], 0, B.xy - 1), 0)).xy * 2;
        float cost = Cost(p, v) + A.w * (abs(v.x) + abs(v.y));
        if (cost < best) { best = cost; mv = v; }
    }
    float2 start = mv;
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++) {
            float2 v = start + float2(x, y);
            float cost = Cost(p, v) + A.w * (abs(v.x) + abs(v.y));
            if (cost < best) { best = cost; mv = v; }
        }
    if (B.z != 0) {
        float here = Cost(p, mv);
        float left = Cost(p, mv - float2(1, 0)), right = Cost(p, mv + float2(1, 0));
        float up = Cost(p, mv - float2(0, 1)), down = Cost(p, mv + float2(0, 1));
        float curve = left - 2 * here + right;
        float2 part = 0;
        if (curve > 1e-5) part.x = clamp(0.5 * (left - right) / curve, -0.5, 0.5);
        curve = up - 2 * here + down;
        if (curve > 1e-5) part.y = clamp(0.5 * (up - down) / curve, -0.5, 0.5);
        mv += part;
    }
    U0[id.xy] = float4(mv, 0, 0);
}

// Mediana 3x3 dos vetores (T2) tira os soltos; depois o vetor só vale se casar melhor do que "parado",
// o que mantém a interface do jogo imóvel. B.xy = tamanho do nível.
[numthreads(8, 8, 1)] void Median(uint3 id : SV_DispatchThreadID) {
    float vx[9], vy[9];
    int count = 0;
    for (int j = -1; j <= 1; j++)
        for (int i = -1; i <= 1; i++) {
            float2 v = T2.Load(int3(clamp(int2(id.xy) + int2(i, j), 0, B.xy - 1), 0)).xy;
            vx[count] = v.x;
            vy[count] = v.y;
            count++;
        }
    for (int a = 0; a < 5; a++)
        for (int b = a + 1; b < 9; b++) {
            if (vx[b] < vx[a]) { float t = vx[a]; vx[a] = vx[b]; vx[b] = t; }
            if (vy[b] < vy[a]) { float t = vy[a]; vy[a] = vy[b]; vy[b] = t; }
        }
    float2 mv = float2(vx[4], vy[4]);
    float2 p = id.xy + 0.5;
    if (Cost(p, mv) > Cost(p, 0) - A.z) mv = 0;
    U0[id.xy] = float4(mv, 0, 0);
}

// Vetores do nível 0 (T0) -> textura de movimento do modelo, em pixels dela. A.xy = escala,
// A.z = limite do corte de cena (T1 = diferença média), B.xy = tamanho do nível 0, B.z = lado do bloco.
[numthreads(8, 8, 1)] void Finish(uint3 id : SV_DispatchThreadID) {
    float2 mv = T0.Load(int3(min(int2(id.xy) / B.z, B.xy - 1), 0)).xy * A.xy;
    if (T1.Load(int3(0, 0, 0)).r > A.z) mv = 0;
    U0[id.xy] = float4(mv, 0, 0);
}

struct Screen { float4 position : SV_Position; float2 uv : TEXCOORD0; };

Screen ComposeVS(uint id : SV_VertexID) {
    Screen o;
    o.uv = float2((id << 1) & 2, id & 2);
    o.position = float4(o.uv * float2(2, -2) + float2(-1, 1), 0, 1);
    return o;
}

// T0 = captura, T1 = o que o modelo recebeu, T2 = o que o modelo devolveu. Com o modelo abaixo do
// tamanho da imagem (B.x = 1), só a mudança feita por ele é ampliada, e a captura guarda o detalhe.
float4 ComposePS(Screen i) : SV_Target {
    float3 result = T2.SampleLevel(Lin, i.uv, 0).rgb;
    if (B.x != 0)
        result = saturate(T0.SampleLevel(Pt, i.uv, 0).rgb + result - T1.SampleLevel(Lin, i.uv, 0).rgb);
    return float4(result, 1);
}

// Quadro gerado entre dois quadros do modelo: T0 = o mais novo, T1 = o anterior, T2 = movimento do novo
// para o anterior. A.xy = movimento em fração da imagem, A.z = ponto do caminho (0 = anterior, 1 = novo).
float4 InterpPS(Screen i) : SV_Target {
    float2 v = T2.SampleLevel(Lin, i.uv, 0).xy * A.xy;
    float3 newer = T0.SampleLevel(Lin, i.uv - (1 - A.z) * v, 0).rgb;
    float3 older = T1.SampleLevel(Lin, i.uv + A.z * v, 0).rgb;
    // Onde os dois não batem (movimento que a estimativa não achou), misturar daria imagem dupla:
    // ali entra só o quadro mais próximo no tempo.
    float3 gap = abs(newer - older);
    float apart = saturate((max(gap.r, max(gap.g, gap.b)) - 0.08) * 6);
    return float4(lerp(lerp(older, newer, A.z), A.z < 0.5 ? older : newer, apart), 1);
}
)hlsl";

enum Pso { kPrepare, kZero, kLuma, kDown, kDiff, kSearch, kRefine, kMedian, kFinish, kComputeCount, kCompose = kComputeCount, kInterp, kPsoCount };
const char* const kEntries[kComputeCount] = {"Prepare", "Zero", "Luma", "Down", "Diff", "Search", "Refine", "Median", "Finish"};

constexpr int kLevels = 4;   // níveis da pirâmide de movimento
constexpr int kPerPass = 5;  // 4 texturas de leitura + 1 de escrita por passe
enum Pass {
    pPrepare, pZeroColor, pZeroMotion, pZeroDepth, pLuma, pDown1, pDown2, pDown3, pDiff, pSearch,
    pRefine0, pRefine1, pRefine2, pMedian, pFinish, pCompose,
    pInterp0, pInterp1, pInterp2, pCount
};

constexpr float kStillBonus = 0.004f;   // cerca de 1/255: abaixo disso é ruído, fica parado
constexpr float kLengthCost = 0.00005f; // desempata a favor do vetor mais curto
constexpr float kSceneCut = 0.24f;      // diferença média de luma que indica troca de cena
constexpr float kBlack = 1.0f / 512;    // brilho médio abaixo disso: a captura veio preta
constexpr int kSearchRadius = 3;

const D3D12_RESOURCE_STATES kUav = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
const D3D12_RESOURCE_STATES kNpsr = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
const D3D12_RESOURCE_STATES kRead = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;

struct Tex {
    com_ptr<ID3D12Resource> res;
    D3D12_RESOURCE_STATES state = D3D12_RESOURCE_STATE_COMMON;
    UINT w = 0, h = 0;
};

// ------------------------------------------------------------------------------------------------
// Limite de quadros do driver para programas em segundo plano
// ------------------------------------------------------------------------------------------------
// O driver da NVIDIA segura em poucos quadros por segundo (20 neste PC) todo programa que não é o dono da
// janela em foco, e a janela do Astral nunca recebe o foco: mouse e teclado ficam com o jogo. Por isso,
// só dentro do processo do Astral e só para os módulos do driver de vídeo, a pergunta "qual janela está
// em foco?" é respondida com a janela do Astral enquanto ela está na tela. O jogo e o processo dele não
// são tocados, e o próprio motor continua recebendo a resposta verdadeira.
std::atomic<HWND> g_front{nullptr};

HWND WINAPI DriverForeground() {
    HWND ours = g_front.load();
    return ours ? ours : GetForegroundWindow();
}

struct ForegroundPatch {
    ULONG_PTR* slot;
    ULONG_PTR original;
};
std::vector<ForegroundPatch> g_foreground_patches;

void SetImport(ULONG_PTR* slot, ULONG_PTR value) {
    DWORD old = 0;
    if (!VirtualProtect(slot, sizeof(*slot), PAGE_READWRITE, &old)) return;
    *slot = value;
    VirtualProtect(slot, sizeof(*slot), old, &old);
}

void AnswerDriverForeground() {
    const ULONG_PTR real = reinterpret_cast<ULONG_PTR>(GetProcAddress(GetModuleHandleW(L"user32.dll"), "GetForegroundWindow"));
    HMODULE modules[1024];
    DWORD bytes = 0;
    if (!real || !K32EnumProcessModules(GetCurrentProcess(), modules, sizeof(modules), &bytes)) return;
    for (DWORD i = 0; i < std::min<DWORD>(bytes / sizeof(HMODULE), 1024); ++i) {
        wchar_t path[MAX_PATH]{};
        GetModuleFileNameW(modules[i], path, MAX_PATH);
        CharLowerW(path);
        if (!wcsstr(path, L"\\driverstore\\")) continue;  // só os módulos do driver de vídeo
        BYTE* base = reinterpret_cast<BYTE*>(modules[i]);
        auto* nt = reinterpret_cast<IMAGE_NT_HEADERS*>(base + reinterpret_cast<IMAGE_DOS_HEADER*>(base)->e_lfanew);
        const IMAGE_DATA_DIRECTORY& imports = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
        if (!imports.VirtualAddress) continue;
        for (auto* entry = reinterpret_cast<IMAGE_IMPORT_DESCRIPTOR*>(base + imports.VirtualAddress); entry->Name; ++entry)
            for (auto* thunk = reinterpret_cast<IMAGE_THUNK_DATA*>(base + entry->FirstThunk); thunk->u1.Function; ++thunk)
                if (thunk->u1.Function == real) {
                    g_foreground_patches.push_back({&thunk->u1.Function, real});
                    SetImport(&thunk->u1.Function, reinterpret_cast<ULONG_PTR>(&DriverForeground));
                    Log("foco respondido para %ls", wcsrchr(path, L'\\') + 1);
                }
    }
}

void RestoreDriverForeground() {
    g_front = nullptr;
    for (const ForegroundPatch& patch : g_foreground_patches) SetImport(patch.slot, patch.original);
    g_foreground_patches.clear();
}

LRESULT CALLBACK OverlayProc(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
    if (message == WM_NCHITTEST) return HTTRANSPARENT;
    if (message == WM_MOUSEACTIVATE) return MA_NOACTIVATE;
    return DefWindowProcW(window, message, wparam, lparam);
}
const wchar_t kOverlayClass[] = L"AstralVisionDlss5";

// MinUpdateInterval só existe no SDK 26100 em diante; sem ele o Windows 11 24H2 limita a captura a 60 quadros/s.
template <typename Session>
auto AllowFastUpdates(Session& session, int) -> decltype(session.MinUpdateInterval(winrt::Windows::Foundation::TimeSpan{}), bool()) {
    session.MinUpdateInterval(std::chrono::milliseconds(1));
    return true;
}
template <typename Session>
bool AllowFastUpdates(Session&, long) { return false; }

// O quadro mais novo da captura. Quem guarda é a thread da captura; o motor só retira.
struct Latest {
    std::mutex mu;
    wgc::Direct3D11CaptureFrame frame{nullptr};
    std::atomic<unsigned> arrived{0};  // quadros que a captura entregou, para o registro de desempenho
};

// ------------------------------------------------------------------------------------------------
// Motor
// ------------------------------------------------------------------------------------------------
struct Engine {
    std::wstring runtime_path, data_dir;
    HWND target = nullptr;
    int scale = 100, preset = 0;
    bool frame_gen = false;
    int kind = 0;  // 0 = DLSS 5, 1 = DLSS 4.5 (Super Resolution em modo DLAA; `preset` é a letra do modelo)
    Tex depth;     // o DLSS 4.5 exige profundidade; a captura não tem, vai uma textura zerada
    HANDLE stop = nullptr;

    com_ptr<IDXGIFactory6> factory;
    com_ptr<IDXGIAdapter1> adapter;
    com_ptr<ID3D12Device> dev;
    com_ptr<ID3D12CommandQueue> queue;
    com_ptr<ID3D12CommandAllocator> alloc;
    com_ptr<ID3D12GraphicsCommandList> list;
    com_ptr<ID3D12Fence> fence;
    UINT64 fence_value = 0;
    HANDLE fence_event = nullptr;
    com_ptr<ID3D12DescriptorHeap> heap, rtv_heap;
    UINT heap_step = 0, rtv_step = 0;
    com_ptr<ID3D12RootSignature> root;
    com_ptr<ID3D12PipelineState> pso[kPsoCount];

    com_ptr<ID3D11Device5> dev11;
    com_ptr<ID3D11DeviceContext4> ctx11;
    com_ptr<ID3D12Fence> shared_fence;
    com_ptr<ID3D11Fence> shared_fence11;
    UINT64 shared_value = 0;
    com_ptr<ID3D11Texture2D> shared11;
    wgd::Direct3D11::IDirect3DDevice winrt_device{nullptr};
    wgc::GraphicsCaptureItem item{nullptr};
    wgc::Direct3D11CaptureFramePool pool{nullptr};
    wgc::GraphicsCaptureSession session{nullptr};
    int pool_w = 0, pool_h = 0;
    HANDLE frame_event = nullptr;
    std::shared_ptr<Latest> latest;
    bool crop_logged = false;

    Ngx ngx;
    Params* params = nullptr;
    NgxHandle* feature = nullptr;
    bool ngx_ready = false;
    bool poisoned = false;  // falha nativa: o estado do runtime e do driver é desconhecido, nada é liberado

    UINT w = 0, h = 0, nw = 0, nh = 0;
    Tex src, color, motion, out, luma[kLevels], prev[kLevels], mv[kLevels], median, diff;
    com_ptr<ID3D12Resource> diff_read;
    int levels = 0, block = 1;
    bool have_prev = false;
    float last_diff = 0, last_light = 1;
    double tick_ms = 0, gpu_ms = 0;  // gpu_ms = espera pela GPU no último quadro
    // Geração de quadros: os últimos quadros prontos ficam em `final` (com o movimento em `mkeep`) e vão à
    // tela por uma fila própria, enquanto a fila principal já trabalha no quadro seguinte. Com `have_pair`,
    // a cada `tick_step` a tela recebe um quadro no ponto do caminho entre o anterior e `newest` que o
    // relógio indica, até chegar em `newest`: os quadros mostrados acompanham a taxa do monitor.
    com_ptr<ID3D12CommandQueue> queue2;
    com_ptr<ID3D12CommandAllocator> alloc2;
    com_ptr<ID3D12GraphicsCommandList> list2;
    com_ptr<ID3D12Fence> fence2;
    UINT64 value2 = 0;
    bool busy2 = false;
    HANDLE fence2_event = nullptr;
    Tex final[3], mkeep[3];
    int newest = 0, presented = 0, made = 0;  // mostrados e gerados desde a última leitura do laço
    bool have_final = false, have_pair = false, generating = false;
    double period_ms = 0, refresh_ms = 1000.0 / 60, last_done = 0;
    double pair_start = 0, pair_ms = 0, tick_step = 0, next_tick = 0;

    HWND overlay = nullptr;
    bool shown = false;
    RECT placed{};
    com_ptr<IDXGISwapChain3> swap;
    com_ptr<ID3D12Resource> back[3];
    com_ptr<IDCompositionDevice> dcomp;
    com_ptr<IDCompositionTarget> dcomp_target;
    com_ptr<IDCompositionVisual> visual;

    // ---------------------------------------------------------------- GPU
    bool InitGpu() {
        HRESULT hr = CreateDXGIFactory2(0, IID_PPV_ARGS(factory.put()));
        if (FAILED(hr)) return Fail(kDevice, hr, "CreateDXGIFactory2");
        for (UINT i = 0;; ++i) {
            com_ptr<IDXGIAdapter1> candidate;
            if (factory->EnumAdapterByGpuPreference(i, DXGI_GPU_PREFERENCE_HIGH_PERFORMANCE, IID_PPV_ARGS(candidate.put())) != S_OK) break;
            DXGI_ADAPTER_DESC1 desc{};
            candidate->GetDesc1(&desc);
            if (desc.VendorId == 0x10DE && !(desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE)) {
                Log("placa: %ls", desc.Description);
                adapter = candidate;
                break;
            }
        }
        if (!adapter) return Fail(kAdapter, 0, "nenhuma placa NVIDIA");

        hr = D3D12CreateDevice(adapter.get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(dev.put()));
        if (FAILED(hr)) return Fail(kDevice, hr, "D3D12CreateDevice");
        D3D12_COMMAND_QUEUE_DESC queue_desc{};
        queue_desc.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        if (FAILED(hr = dev->CreateCommandQueue(&queue_desc, IID_PPV_ARGS(queue.put())))) return Fail(kDevice, hr, "fila");
        if (FAILED(hr = dev->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(alloc.put())))) return Fail(kDevice, hr, "alocador");
        if (FAILED(hr = dev->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, alloc.get(), nullptr, IID_PPV_ARGS(list.put())))) return Fail(kDevice, hr, "lista");
        if (FAILED(hr = dev->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(fence.put())))) return Fail(kDevice, hr, "fence");
        fence_event = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        if (frame_gen) {
            if (FAILED(hr = dev->CreateCommandQueue(&queue_desc, IID_PPV_ARGS(queue2.put())))) return Fail(kDevice, hr, "fila de tela");
            if (FAILED(hr = dev->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(alloc2.put())))) return Fail(kDevice, hr, "alocador de tela");
            if (FAILED(hr = dev->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, alloc2.get(), nullptr, IID_PPV_ARGS(list2.put())))) return Fail(kDevice, hr, "lista de tela");
            if (FAILED(hr = dev->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(fence2.put())))) return Fail(kDevice, hr, "fence de tela");
            fence2_event = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        }

        D3D12_DESCRIPTOR_HEAP_DESC heap_desc{D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV, pCount * kPerPass, D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE, 0};
        if (FAILED(hr = dev->CreateDescriptorHeap(&heap_desc, IID_PPV_ARGS(heap.put())))) return Fail(kDevice, hr, "descritores");
        D3D12_DESCRIPTOR_HEAP_DESC rtv_desc{D3D12_DESCRIPTOR_HEAP_TYPE_RTV, 6, D3D12_DESCRIPTOR_HEAP_FLAG_NONE, 0};  // 3 da tela + 3 de `final`
        if (FAILED(hr = dev->CreateDescriptorHeap(&rtv_desc, IID_PPV_ARGS(rtv_heap.put())))) return Fail(kDevice, hr, "descritores de tela");
        heap_step = dev->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        rtv_step = dev->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_RTV);

        // Dispositivo D3D11 na mesma placa: a captura do Windows só entrega texturas D3D11.
        const D3D_FEATURE_LEVEL levels11[] = {D3D_FEATURE_LEVEL_11_1, D3D_FEATURE_LEVEL_11_0};
        com_ptr<ID3D11Device> base;
        com_ptr<ID3D11DeviceContext> base_ctx;
        hr = D3D11CreateDevice(adapter.get(), D3D_DRIVER_TYPE_UNKNOWN, nullptr, D3D11_CREATE_DEVICE_BGRA_SUPPORT, levels11, 2,
                               D3D11_SDK_VERSION, base.put(), nullptr, base_ctx.put());
        if (FAILED(hr)) return Fail(kDevice, hr, "D3D11CreateDevice");
        dev11 = base.try_as<ID3D11Device5>();
        ctx11 = base_ctx.try_as<ID3D11DeviceContext4>();
        if (!dev11 || !ctx11) return Fail(kDevice, E_NOINTERFACE, "D3D11.4");
        if (auto protect = base_ctx.try_as<ID3D11Multithread>()) protect->SetMultithreadProtected(TRUE);

        // O D3D11 avisa por esta fence quando o quadro capturado terminou de ser copiado.
        HANDLE handle = nullptr;
        if (FAILED(hr = dev->CreateFence(0, D3D12_FENCE_FLAG_SHARED, IID_PPV_ARGS(shared_fence.put())))) return Fail(kDevice, hr, "fence compartilhada");
        if (FAILED(hr = dev->CreateSharedHandle(shared_fence.get(), nullptr, GENERIC_ALL, nullptr, &handle))) return Fail(kDevice, hr, "fence compartilhada");
        hr = dev11->OpenSharedFence(handle, IID_PPV_ARGS(shared_fence11.put()));
        CloseHandle(handle);
        if (FAILED(hr)) return Fail(kDevice, hr, "OpenSharedFence");
        AnswerDriverForeground();
        return InitPipelines();
    }

    bool InitPipelines() {
        D3D12_DESCRIPTOR_RANGE srv{D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 4, 0, 0, 0};
        D3D12_DESCRIPTOR_RANGE uav{D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 0, 0, 0};
        D3D12_ROOT_PARAMETER param[3]{};
        param[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        param[0].DescriptorTable = {1, &srv};
        param[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        param[1].DescriptorTable = {1, &uav};
        param[2].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        param[2].Constants = {0, 0, 8};
        D3D12_STATIC_SAMPLER_DESC sampler[2]{};
        sampler[0].Filter = D3D12_FILTER_MIN_MAG_LINEAR_MIP_POINT;
        sampler[0].AddressU = sampler[0].AddressV = sampler[0].AddressW = D3D12_TEXTURE_ADDRESS_MODE_CLAMP;
        sampler[0].MaxAnisotropy = 1;
        sampler[0].ComparisonFunc = D3D12_COMPARISON_FUNC_ALWAYS;
        sampler[0].MaxLOD = D3D12_FLOAT32_MAX;
        sampler[1] = sampler[0];
        sampler[1].Filter = D3D12_FILTER_MIN_MAG_MIP_POINT;
        sampler[1].ShaderRegister = 1;
        D3D12_ROOT_SIGNATURE_DESC root_desc{3, param, 2, sampler, D3D12_ROOT_SIGNATURE_FLAG_NONE};
        com_ptr<ID3DBlob> blob, error;
        HRESULT hr = D3D12SerializeRootSignature(&root_desc, D3D_ROOT_SIGNATURE_VERSION_1, blob.put(), error.put());
        if (FAILED(hr)) return Fail(kDevice, hr, "assinatura raiz");
        if (FAILED(hr = dev->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(), IID_PPV_ARGS(root.put())))) return Fail(kDevice, hr, "assinatura raiz");

        for (int i = 0; i < kComputeCount; ++i) {
            com_ptr<ID3DBlob> code = Compile(kEntries[i], "cs_5_0");
            if (!code) return false;
            D3D12_COMPUTE_PIPELINE_STATE_DESC desc{};
            desc.pRootSignature = root.get();
            desc.CS = {code->GetBufferPointer(), code->GetBufferSize()};
            if (FAILED(hr = dev->CreateComputePipelineState(&desc, IID_PPV_ARGS(pso[i].put())))) return Fail(kDevice, hr, kEntries[i]);
        }
        com_ptr<ID3DBlob> vs = Compile("ComposeVS", "vs_5_0"), ps = Compile("ComposePS", "ps_5_0");
        if (!vs || !ps) return false;
        D3D12_GRAPHICS_PIPELINE_STATE_DESC desc{};
        desc.pRootSignature = root.get();
        desc.VS = {vs->GetBufferPointer(), vs->GetBufferSize()};
        desc.PS = {ps->GetBufferPointer(), ps->GetBufferSize()};
        desc.BlendState.RenderTarget[0].RenderTargetWriteMask = D3D12_COLOR_WRITE_ENABLE_ALL;
        desc.SampleMask = UINT_MAX;
        desc.RasterizerState.FillMode = D3D12_FILL_MODE_SOLID;
        desc.RasterizerState.CullMode = D3D12_CULL_MODE_NONE;
        desc.PrimitiveTopologyType = D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
        desc.NumRenderTargets = 1;
        desc.RTVFormats[0] = DXGI_FORMAT_R8G8B8A8_UNORM;
        desc.SampleDesc.Count = 1;
        if (FAILED(hr = dev->CreateGraphicsPipelineState(&desc, IID_PPV_ARGS(pso[kCompose].put())))) return Fail(kDevice, hr, "Compose");
        com_ptr<ID3DBlob> interp = Compile("InterpPS", "ps_5_0");
        if (!interp) return false;
        desc.PS = {interp->GetBufferPointer(), interp->GetBufferSize()};
        if (FAILED(hr = dev->CreateGraphicsPipelineState(&desc, IID_PPV_ARGS(pso[kInterp].put())))) return Fail(kDevice, hr, "Interp");
        BindState();
        return true;
    }

    com_ptr<ID3DBlob> Compile(const char* entry, const char* target_profile) {
        com_ptr<ID3DBlob> code, error;
        HRESULT hr = D3DCompile(kShaders, sizeof(kShaders) - 1, "astral_dlss5", nullptr, nullptr, entry, target_profile,
                                D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, code.put(), error.put());
        if (FAILED(hr)) {
            if (error) Log("shader %s: %s", entry, static_cast<const char*>(error->GetBufferPointer()));
            Fail(kDevice, hr, entry);
            return nullptr;
        }
        return code;
    }

    // O modelo troca heaps e assinatura da lista de comandos: tudo é religado depois dele.
    void BindState() {
        ID3D12DescriptorHeap* heaps[] = {heap.get()};
        list->SetDescriptorHeaps(1, heaps);
        list->SetComputeRootSignature(root.get());
        list->SetGraphicsRootSignature(root.get());
    }

    // Manda a lista para a GPU sem esperar; devolve o valor da fence que marca o fim dela.
    UINT64 Execute() {
        list->Close();
        ID3D12CommandList* lists[] = {list.get()};
        queue->ExecuteCommandLists(1, lists);
        queue->Signal(fence.get(), ++fence_value);
        return fence_value;
    }

    bool WaitFence(UINT64 value, DWORD timeout_ms) {
        bool done = true;
        // Em laço: o evento pode ter ficado sinalizado por uma espera anterior.
        while (done && fence->GetCompletedValue() < value) {
            fence->SetEventOnCompletion(value, fence_event);
            done = WaitForSingleObject(fence_event, timeout_ms) == WAIT_OBJECT_0;
        }
        if (!done || fence->GetCompletedValue() == UINT64_MAX) return Fail(kGpuLost, dev->GetDeviceRemovedReason(), "a GPU não respondeu");
        return true;
    }

    // Espera o último desenho da fila de tela terminar.
    bool Settle2() {
        if (!busy2) return true;
        busy2 = false;
        bool done = true;
        if (fence2->GetCompletedValue() < value2) {
            fence2->SetEventOnCompletion(value2, fence2_event);
            done = WaitForSingleObject(fence2_event, 5000) == WAIT_OBJECT_0;
        }
        if (!done || fence2->GetCompletedValue() == UINT64_MAX) return Fail(kGpuLost, dev->GetDeviceRemovedReason(), "a GPU não respondeu");
        alloc2->Reset();
        list2->Reset(alloc2.get(), nullptr);
        return true;
    }

    // Desenha no buffer atual da tela, pela fila de tela, o quadro no ponto `at` do caminho entre o
    // anterior e `newest` (1 = o próprio `newest`), espera e mostra.
    bool Draw2(float at) {
        const int pass = pInterp0 + newest;
        const float ax = 1.0f / nw, ay = 1.0f / nh;
        if (!Settle2()) return false;
        const UINT index = swap->GetCurrentBackBufferIndex();
        D3D12_RESOURCE_BARRIER barrier{};
        barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        barrier.Transition = {back[index].get(), D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, D3D12_RESOURCE_STATE_PRESENT, D3D12_RESOURCE_STATE_RENDER_TARGET};
        list2->ResourceBarrier(1, &barrier);
        D3D12_CPU_DESCRIPTOR_HANDLE rtv = Rtv(index);
        D3D12_VIEWPORT viewport{0, 0, float(w), float(h), 0, 1};
        D3D12_RECT scissor{0, 0, LONG(w), LONG(h)};
        const float constants[8] = {ax, ay, at};
        ID3D12DescriptorHeap* heaps[] = {heap.get()};
        list2->SetDescriptorHeaps(1, heaps);
        list2->SetGraphicsRootSignature(root.get());
        list2->OMSetRenderTargets(1, &rtv, FALSE, nullptr);
        list2->RSSetViewports(1, &viewport);
        list2->RSSetScissorRects(1, &scissor);
        list2->SetPipelineState(pso[kInterp].get());
        list2->SetGraphicsRootDescriptorTable(0, Gpu(pass, 0));
        list2->SetGraphicsRootDescriptorTable(1, Gpu(pass, 4));
        list2->SetGraphicsRoot32BitConstants(2, 8, constants, 0);
        list2->IASetPrimitiveTopology(D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        list2->DrawInstanced(3, 1, 0, 0);
        std::swap(barrier.Transition.StateBefore, barrier.Transition.StateAfter);
        list2->ResourceBarrier(1, &barrier);
        list2->Close();
        ID3D12CommandList* lists[] = {list2.get()};
        queue2->ExecuteCommandLists(1, lists);
        queue2->Signal(fence2.get(), ++value2);
        busy2 = true;
        // Sincronizado com o monitor (vsync): cada quadro fica na tela uma atualização inteira.
        if (!Settle2() || !Show(1)) return false;
        ++presented;
        return true;
    }

    double NowMs() {
        LARGE_INTEGER now;
        QueryPerformanceCounter(&now);
        return double(now.QuadPart) * tick_ms;
    }

    // Na hora marcada, mostra o próximo quadro do caminho entre os dois últimos quadros do modelo.
    bool Tick() {
        const double now = NowMs();
        if (!have_pair || now < next_tick) return true;
        const float at = float(std::min(1.0, (now - pair_start) / pair_ms));
        next_tick = std::max(next_tick + tick_step, now);
        if (at >= 1) have_pair = false;  // chegou no quadro real: espera o próximo par
        else ++made;
        return Draw2(at);
    }

    bool Show(UINT sync = 0) {
        HRESULT hr = swap->Present(sync, 0);
        return SUCCEEDED(hr) || Fail(kGpuLost, hr, "Present");
    }

    bool Submit(DWORD timeout_ms) {
        if (!WaitFence(Execute(), timeout_ms)) return false;
        alloc->Reset();
        list->Reset(alloc.get(), nullptr);
        BindState();
        return true;
    }

    D3D12_CPU_DESCRIPTOR_HANDLE Cpu(int pass, int index) {
        D3D12_CPU_DESCRIPTOR_HANDLE handle = heap->GetCPUDescriptorHandleForHeapStart();
        handle.ptr += SIZE_T(pass * kPerPass + index) * heap_step;
        return handle;
    }
    D3D12_GPU_DESCRIPTOR_HANDLE Gpu(int pass, int index) {
        D3D12_GPU_DESCRIPTOR_HANDLE handle = heap->GetGPUDescriptorHandleForHeapStart();
        handle.ptr += UINT64(pass * kPerPass + index) * heap_step;
        return handle;
    }
    D3D12_CPU_DESCRIPTOR_HANDLE Rtv(int index) {
        D3D12_CPU_DESCRIPTOR_HANDLE handle = rtv_heap->GetCPUDescriptorHandleForHeapStart();
        handle.ptr += SIZE_T(index) * rtv_step;
        return handle;
    }

    void Bind(int pass, std::initializer_list<const Tex*> reads, const Tex* write) {
        D3D12_SHADER_RESOURCE_VIEW_DESC none{};
        none.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        none.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
        none.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
        none.Texture2D.MipLevels = 1;
        int index = 0;
        for (const Tex* tex : reads) dev->CreateShaderResourceView(tex->res.get(), nullptr, Cpu(pass, index++));
        for (; index < 4; ++index) dev->CreateShaderResourceView(nullptr, &none, Cpu(pass, index));
        D3D12_UNORDERED_ACCESS_VIEW_DESC no_write{};
        no_write.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        no_write.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
        dev->CreateUnorderedAccessView(write ? write->res.get() : nullptr, nullptr, write ? nullptr : &no_write, Cpu(pass, 4));
    }

    bool MakeTex(Tex& tex, UINT width, UINT height, DXGI_FORMAT format,
                 D3D12_RESOURCE_FLAGS flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS) {
        D3D12_HEAP_PROPERTIES heap_props{D3D12_HEAP_TYPE_DEFAULT};
        D3D12_RESOURCE_DESC desc{};
        desc.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        desc.Width = width;
        desc.Height = height;
        desc.DepthOrArraySize = 1;
        desc.MipLevels = 1;
        desc.Format = format;
        desc.SampleDesc.Count = 1;
        desc.Flags = flags;
        tex = Tex{};
        HRESULT hr = dev->CreateCommittedResource(&heap_props, D3D12_HEAP_FLAG_NONE, &desc, kNpsr, nullptr, IID_PPV_ARGS(tex.res.put()));
        if (FAILED(hr)) return Fail(kDevice, hr, "textura");
        tex.state = kNpsr;
        tex.w = width;
        tex.h = height;
        return true;
    }

    void To(Tex& tex, D3D12_RESOURCE_STATES state) {
        if (tex.state == state) return;
        D3D12_RESOURCE_BARRIER barrier{};
        barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        barrier.Transition = {tex.res.get(), D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, tex.state, state};
        list->ResourceBarrier(1, &barrier);
        tex.state = state;
    }

    // Um passe de computação: escreve em `target`, que volta a ser só leitura em seguida.
    void Run(int pipeline, int pass, Tex& target, float a0 = 0, float a1 = 0, float a2 = 0, float a3 = 0,
             int b0 = 0, int b1 = 0, int b2 = 0, int b3 = 0) {
        const float a[4] = {a0, a1, a2, a3};
        const int b[4] = {b0, b1, b2, b3};
        uint32_t constants[8];
        memcpy(constants, a, sizeof(a));
        memcpy(constants + 4, b, sizeof(b));
        To(target, kUav);
        list->SetPipelineState(pso[pipeline].get());
        list->SetComputeRootDescriptorTable(0, Gpu(pass, 0));
        list->SetComputeRootDescriptorTable(1, Gpu(pass, 4));
        list->SetComputeRoot32BitConstants(2, 8, constants, 0);
        list->Dispatch((target.w + 7) / 8, (target.h + 7) / 8, 1);
        To(target, kNpsr);
    }

    // ---------------------------------------------------------------- modelo
    bool NgxFail(int stage, NgxResult result, const char* what) {
        if (result != kNgxCrashed) return Fail(stage, result, what);
        poisoned = true;
        return Fail(stage, g_ngx_exception, what);
    }

    bool InitNgx() {
        // As dependências do runtime só vêm do System32, nunca da pasta onde ele está.
        ngx.dll = LoadLibraryExW(runtime_path.c_str(), nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
        if (!ngx.dll) return Fail(kRuntime, GetLastError(), "LoadLibraryExW");
        ngx.init = reinterpret_cast<decltype(ngx.init)>(GetProcAddress(ngx.dll, "NVSDK_NGX_D3D12_Init_Ext"));
        ngx.create = reinterpret_cast<decltype(ngx.create)>(GetProcAddress(ngx.dll, "NVSDK_NGX_D3D12_CreateFeature"));
        ngx.evaluate = reinterpret_cast<decltype(ngx.evaluate)>(GetProcAddress(ngx.dll, "NVSDK_NGX_D3D12_EvaluateFeature"));
        ngx.release = reinterpret_cast<decltype(ngx.release)>(GetProcAddress(ngx.dll, "NVSDK_NGX_D3D12_ReleaseFeature"));
        ngx.shutdown = reinterpret_cast<decltype(ngx.shutdown)>(GetProcAddress(ngx.dll, "NVSDK_NGX_D3D12_Shutdown1"));
        if (!ngx.init || !ngx.create || !ngx.evaluate || !ngx.release) return Fail(kRuntime, ERROR_PROC_NOT_FOUND, "exports do runtime");
        params = new Params();
        NgxResult result = CallInit(ngx, data_dir.c_str(), dev.get(), params);
        Log("Init_Ext: 0x%08X", result);
        if (!NgxOk(result)) return NgxFail(kNgxInit, result, "Init_Ext");
        ngx_ready = true;
        return true;
    }

    void SetTuning() {
        params->Set("DLSSNR.Enabled", 1u);
        params->Set("DLSSNR.Intensity", 1.0f);
        params->Set("DLSSNR.LocalToneStrength", 1.0f);
        params->Set("DLSSNR.LocalStructureStrength", 1.0f);
        params->Set("DLSSNR.SkinStructureStrength", 0.0f);
        params->Set("DLSSNR.UseAutoMask", 1u);
        params->Set("DLSSNR.Style", 0u);
        params->Set("DLSSNR.UICorrection", 1u);
    }

    // Espera: color e motion em leitura (NPSR), out em escrita.
    NgxResult Evaluate(bool reset) {
        params->Reset();
        if (kind == 1) {
            params->Set("Color", color.res.get());
            params->Set("MotionVectors", motion.res.get());
            params->Set("Depth", depth.res.get());
            params->Set("Output", out.res.get());
            params->Set("Jitter.Offset.X", 0.0f);
            params->Set("Jitter.Offset.Y", 0.0f);
            params->Set("MV.Scale.X", 1.0f);
            params->Set("MV.Scale.Y", 1.0f);
            params->Set("Sharpness", 0.0f);
            params->Set("Reset", reset ? 1 : 0);
            params->Set("DLSS.Render.Subrect.Dimensions.Width", nw);
            params->Set("DLSS.Render.Subrect.Dimensions.Height", nh);
            NgxResult sr = CallEvaluate(ngx, list.get(), feature, params);
            if (sr != kNgxCrashed) BindState();
            return sr;
        }
        params->Set("DLSSNR.Color", color.res.get());
        params->Set("DLSSNR.MVec", motion.res.get());
        params->Set("DLSSNR.Output", out.res.get());
        for (const char* name : {"DLSSNR.ColorSubrectBaseX", "DLSSNR.ColorSubrectBaseY", "DLSSNR.MVecSubrectBaseX",
                                 "DLSSNR.MVecSubrectBaseY", "DLSSNR.OutputSubrectBaseX", "DLSSNR.OutputSubrectBaseY"})
            params->Set(name, 0u);
        for (const char* name : {"DLSSNR.ColorSubrectWidth", "DLSSNR.MVecSubrectWidth", "DLSSNR.OutputSubrectWidth"}) params->Set(name, nw);
        for (const char* name : {"DLSSNR.ColorSubrectHeight", "DLSSNR.MVecSubrectHeight", "DLSSNR.OutputSubrectHeight"}) params->Set(name, nh);
        params->Set("DLSSNR.MVecScaleX", 1.0f);
        params->Set("DLSSNR.MVecScaleY", 1.0f);
        params->Set("DLSSNR.Reset", reset ? 1u : 0u);
        SetTuning();
        NgxResult result = CallEvaluate(ngx, list.get(), feature, params);
        if (result != kNgxCrashed) BindState();
        return result;
    }

    bool CreateFeature() {
        params->Reset();
        params->Set("CreationNodeMask", 1u);
        params->Set("VisibilityNodeMask", 1u);
        if (kind == 1) {
            // Entrada e saída do mesmo tamanho (DLAA): a imagem capturada já está na resolução final.
            params->Set("Width", nw);
            params->Set("Height", nh);
            params->Set("OutWidth", nw);
            params->Set("OutHeight", nh);
            params->Set("PerfQualityValue", 5);
            params->Set("DLSS.Feature.Create.Flags", 2 | 64);  // movimento na resolução de entrada, exposição automática
            params->Set("DLSS.Hint.Render.Preset.DLAA", static_cast<unsigned int>(preset));
        } else {
            for (const char* name : {"DLSSNR.Width", "DLSSNR.InputWidth", "DLSSNR.OutputWidth", "DLSSNR.Output.Width"}) params->Set(name, nw);
            for (const char* name : {"DLSSNR.Height", "DLSSNR.InputHeight", "DLSSNR.OutputHeight", "DLSSNR.Output.Height"}) params->Set(name, nh);
            params->Set("DLSSNR.Upscaling", 0u);
            params->Set("DLSS.Feature.Create.Flags", 0u);
            params->Set("DLSSNR.Scale", 1.0f);
            params->Set("DLSSNR.ScalingRatio", 1.0f);
            params->Set("DLSSNR.Hint.Render.Preset", static_cast<unsigned int>(preset));
            SetTuning();
        }
        NgxResult result = CallCreate(ngx, kind == 1 ? kNgxSuperResolution : kNgxNeuralFeature, list.get(), params, &feature);
        Log("CreateFeature %ux%u preset %d: 0x%08X", nw, nh, preset, result);
        // Depois de uma falha nativa a lista de comandos ficou pela metade: não é executada.
        if (result == kNgxCrashed) {
            feature = nullptr;
            return NgxFail(kNgxCreate, result, "CreateFeature");
        }
        BindState();
        bool submitted = Submit(30000);
        if (!NgxOk(result) || !feature) {
            feature = nullptr;
            return Fail(kNgxCreate, result, "CreateFeature");
        }
        if (!submitted) return false;

        // As duas primeiras execuções montam o modelo na GPU e podem levar segundos: rodam antes, em branco.
        for (int i = 0; i < 2; ++i) {
            Run(kZero, pZeroColor, color);
            Run(kZero, pZeroMotion, motion);
            if (kind == 1) Run(kZero, pZeroDepth, depth);
            To(out, kUav);
            result = Evaluate(i == 0);
            if (result == kNgxCrashed) return NgxFail(kNgxEvaluate, result, "aquecimento");
            if (!Submit(30000)) return false;
            if (!NgxOk(result)) return Fail(kNgxEvaluate, result, "aquecimento");
        }
        Log("modelo pronto");
        return true;
    }

    void ReleaseFeature() {
        if (!feature) return;
        NgxResult result = CallRelease(ngx, feature);
        Log("ReleaseFeature: 0x%08X", result);
        feature = nullptr;
        if (result == kNgxCrashed) NgxFail(kInternal, result, "ReleaseFeature");
    }

    // ---------------------------------------------------------------- imagem
    bool Resize(UINT width, UINT height) {
        Log("imagem %ux%u", width, height);
        // O último Present ainda pode estar na fila da GPU: espera antes de soltar as telas.
        if (swap && !Submit(5000)) return false;
        ReleaseFeature();
        if (poisoned) return false;
        for (auto& buffer : back) buffer = nullptr;
        shared11 = nullptr;
        w = width;
        h = height;
        nw = std::max(64u, (w * scale / 100) & ~1u);
        nh = std::max(64u, (h * scale / 100) & ~1u);
        have_prev = false;
        last_diff = 0;

        // Quadro capturado: o D3D11 escreve, o D3D12 lê a mesma memória.
        D3D11_TEXTURE2D_DESC shared_desc{};
        shared_desc.Width = w;
        shared_desc.Height = h;
        shared_desc.MipLevels = 1;
        shared_desc.ArraySize = 1;
        shared_desc.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
        shared_desc.SampleDesc.Count = 1;
        shared_desc.BindFlags = D3D11_BIND_SHADER_RESOURCE | D3D11_BIND_RENDER_TARGET;
        shared_desc.MiscFlags = D3D11_RESOURCE_MISC_SHARED | D3D11_RESOURCE_MISC_SHARED_NTHANDLE;
        HRESULT hr = dev11->CreateTexture2D(&shared_desc, nullptr, shared11.put());
        if (FAILED(hr)) return Fail(kCapture, hr, "textura compartilhada");
        HANDLE handle = nullptr;
        if (FAILED(hr = shared11.as<IDXGIResource1>()->CreateSharedHandle(nullptr, DXGI_SHARED_RESOURCE_READ, nullptr, &handle))) return Fail(kCapture, hr, "CreateSharedHandle");
        src = Tex{};
        hr = dev->OpenSharedHandle(handle, IID_PPV_ARGS(src.res.put()));
        CloseHandle(handle);
        if (FAILED(hr)) return Fail(kCapture, hr, "OpenSharedHandle");
        src.w = w;
        src.h = h;

        if (!MakeTex(color, nw, nh, DXGI_FORMAT_R8G8B8A8_UNORM) || !MakeTex(out, nw, nh, DXGI_FORMAT_R8G8B8A8_UNORM) ||
            !MakeTex(motion, nw, nh, DXGI_FORMAT_R16G16_FLOAT) || !MakeTex(diff, 1, 1, DXGI_FORMAT_R32G32_FLOAT))
            return false;

        // Pirâmide de luma: nível 0 com até 960x540, depois metades.
        block = 1;
        while (nw / block > 960 || nh / block > 540) block *= 2;
        UINT lw = (nw + block - 1) / block, lh = (nh + block - 1) / block;
        levels = 0;
        while (levels < kLevels && (levels == 0 || std::min(lw, lh) >= 16)) {
            if (!MakeTex(luma[levels], lw, lh, DXGI_FORMAT_R16_FLOAT) || !MakeTex(prev[levels], lw, lh, DXGI_FORMAT_R16_FLOAT) ||
                !MakeTex(mv[levels], lw, lh, DXGI_FORMAT_R16G16_FLOAT))
                return false;
            ++levels;
            lw = (lw + 1) / 2;
            lh = (lh + 1) / 2;
        }
        if (!MakeTex(median, luma[0].w, luma[0].h, DXGI_FORMAT_R16G16_FLOAT)) return false;

        D3D12_HEAP_PROPERTIES read_heap{D3D12_HEAP_TYPE_READBACK};
        D3D12_RESOURCE_DESC read_desc{};
        read_desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
        read_desc.Width = 256;
        read_desc.Height = 1;
        read_desc.DepthOrArraySize = 1;
        read_desc.MipLevels = 1;
        read_desc.SampleDesc.Count = 1;
        read_desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        diff_read = nullptr;
        if (FAILED(hr = dev->CreateCommittedResource(&read_heap, D3D12_HEAP_FLAG_NONE, &read_desc, D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(diff_read.put()))))
            return Fail(kDevice, hr, "leitura do corte de cena");

        const int last = levels - 1;
        Bind(pPrepare, {&src}, &color);
        Bind(pZeroColor, {}, &color);
        Bind(pZeroMotion, {}, &motion);
        if (kind == 1) {
            if (!MakeTex(depth, nw, nh, DXGI_FORMAT_R32_FLOAT)) return false;
            Bind(pZeroDepth, {}, &depth);
        }
        Bind(pLuma, {&color}, &luma[0]);
        for (int i = 1; i < levels; ++i) Bind(pDown1 + i - 1, {&luma[i - 1]}, &luma[i]);
        Bind(pDiff, {&luma[last], &prev[last]}, &diff);
        Bind(pSearch, {&luma[last], &prev[last]}, &mv[last]);
        for (int i = 0; i < last; ++i) Bind(pRefine0 + i, {&luma[i], &prev[i], &mv[i + 1]}, &mv[i]);
        Bind(pMedian, {&luma[0], &prev[0], &mv[0]}, &median);
        Bind(pFinish, {&median, &diff}, &motion);
        Bind(pCompose, {&src, &color, &out}, nullptr);
        have_final = have_pair = false;
        if (frame_gen) {
            if (!Settle2()) return false;
            for (int i = 0; i < 3; ++i) {
                if (!MakeTex(final[i], w, h, DXGI_FORMAT_R8G8B8A8_UNORM, D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET) ||
                    !MakeTex(mkeep[i], nw, nh, DXGI_FORMAT_R16G16_FLOAT))
                    return false;
                dev->CreateRenderTargetView(final[i].res.get(), nullptr, Rtv(3 + i));
            }
            for (int i = 0; i < 3; ++i) Bind(pInterp0 + i, {&final[i], &final[(i + 2) % 3], &mkeep[i]}, nullptr);
        }

        if (!ResizeSwapChain()) return false;
        {
            std::lock_guard<std::mutex> lock(g_status_mu);
            g_status.width = w;
            g_status.height = h;
            g_status.model_width = nw;
            g_status.model_height = nh;
        }
        return CreateFeature();
    }

    bool ResizeSwapChain() {
        HRESULT hr;
        if (!swap) {
            DXGI_SWAP_CHAIN_DESC1 desc{};
            desc.Width = w;
            desc.Height = h;
            desc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
            desc.SampleDesc.Count = 1;
            desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
            desc.BufferCount = 3;
            desc.Scaling = DXGI_SCALING_STRETCH;
            desc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_SEQUENTIAL;
            desc.AlphaMode = DXGI_ALPHA_MODE_IGNORE;
            com_ptr<IDXGISwapChain1> created;
            // Com geração de quadros a tela tem fila própria: mostrar um quadro não espera o modelo.
            ID3D12CommandQueue* present_queue = frame_gen ? queue2.get() : queue.get();
            if (FAILED(hr = factory->CreateSwapChainForComposition(present_queue, &desc, nullptr, created.put()))) return Fail(kOverlay, hr, "swap chain");
            swap = created.as<IDXGISwapChain3>();
            if (FAILED(hr = visual->SetContent(swap.get())) || FAILED(hr = dcomp->Commit())) return Fail(kOverlay, hr, "composição");
        } else if (FAILED(hr = swap->ResizeBuffers(3, w, h, DXGI_FORMAT_R8G8B8A8_UNORM, 0))) {
            return Fail(kOverlay, hr, "ResizeBuffers");
        }
        for (int i = 0; i < 3; ++i) {
            if (FAILED(hr = swap->GetBuffer(i, IID_PPV_ARGS(back[i].put())))) return Fail(kOverlay, hr, "GetBuffer");
            dev->CreateRenderTargetView(back[i].get(), nullptr, Rtv(i));
        }
        return true;
    }

    // ---------------------------------------------------------------- janela acima do jogo
    bool InitOverlay() {
        HINSTANCE module = reinterpret_cast<HINSTANCE>(&__ImageBase);
        WNDCLASSEXW wc{sizeof(wc)};
        wc.lpfnWndProc = OverlayProc;
        wc.hInstance = module;
        wc.lpszClassName = kOverlayClass;
        if (!RegisterClassExW(&wc) && GetLastError() != ERROR_CLASS_ALREADY_EXISTS) return Fail(kOverlay, GetLastError(), "RegisterClassEx");
        // Em camadas + transparente = o mouse atravessa para o jogo. Sem WDA_EXCLUDEFROMCAPTURE: a janela
        // aparece em capturas de tela como qualquer outra.
        overlay = CreateWindowExW(WS_EX_TOPMOST | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOREDIRECTIONBITMAP,
                                  kOverlayClass, L"Astral Vision DLSS 5", WS_POPUP, 0, 0, 16, 16, nullptr, nullptr, module, nullptr);
        if (!overlay) return Fail(kOverlay, GetLastError(), "CreateWindowEx");
        SetLayeredWindowAttributes(overlay, 0, 255, LWA_ALPHA);
        HRESULT hr = DCompositionCreateDevice(nullptr, __uuidof(IDCompositionDevice), dcomp.put_void());
        if (FAILED(hr)) return Fail(kOverlay, hr, "DCompositionCreateDevice");
        if (FAILED(hr = dcomp->CreateTargetForHwnd(overlay, TRUE, dcomp_target.put()))) return Fail(kOverlay, hr, "CreateTargetForHwnd");
        if (FAILED(hr = dcomp->CreateVisual(visual.put()))) return Fail(kOverlay, hr, "CreateVisual");
        if (FAILED(hr = dcomp_target->SetRoot(visual.get()))) return Fail(kOverlay, hr, "SetRoot");
        return true;
    }

    void Place(const RECT& rect) {
        // Um jogo em tela cheia pode se pôr acima das janelas "sempre no topo": nesse caso sobe de novo.
        bool covered = false;
        HWND above = overlay;
        for (int i = 0; i < 64 && !covered && (above = GetWindow(above, GW_HWNDPREV)) != nullptr; ++i) covered = above == target;
        if (shown && !covered && EqualRect(&rect, &placed)) return;
        SetWindowPos(overlay, HWND_TOPMOST, rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top, SWP_NOACTIVATE | SWP_SHOWWINDOW);
        placed = rect;
        shown = true;
        g_front = overlay;
    }

    void Hide() {
        if (!shown) return;
        g_front = nullptr;
        ShowWindow(overlay, SW_HIDE);
        shown = false;
    }

    // ---------------------------------------------------------------- captura
    bool InitCapture() {
        if (!wgc::GraphicsCaptureSession::IsSupported()) return Fail(kCapture, E_NOTIMPL, "captura não suportada neste Windows");
        com_ptr<::IInspectable> inspectable;
        winrt::check_hresult(CreateDirect3D11DeviceFromDXGIDevice(dev11.as<IDXGIDevice>().get(), inspectable.put()));
        winrt_device = inspectable.as<wgd::Direct3D11::IDirect3DDevice>();
        auto interop = winrt::get_activation_factory<wgc::GraphicsCaptureItem, IGraphicsCaptureItemInterop>();
        winrt::check_hresult(interop->CreateForWindow(target, winrt::guid_of<wgc::IGraphicsCaptureItem>(), winrt::put_abi(item)));
        auto size = item.Size();
        pool_w = size.Width;
        pool_h = size.Height;
        pool = wgc::Direct3D11CaptureFramePool::CreateFreeThreaded(winrt_device, wgd::DirectXPixelFormat::B8G8R8A8UIntNormalized, 2, size);
        session = pool.CreateCaptureSession(item);
        // Cada ajuste depende da versão do Windows; a captura funciona sem eles.
        bool no_cursor = false, no_border = false, fast = false;
        try { session.IsCursorCaptureEnabled(false); no_cursor = true; } catch (...) {}
        try {
            // Sem esta permissão o Windows desenha uma borda amarela em volta da janela capturada.
            wgc::GraphicsCaptureAccess::RequestAccessAsync(wgc::GraphicsCaptureAccessKind::Borderless).wait_for(std::chrono::seconds(2));
        } catch (...) {}
        try { session.IsBorderRequired(false); no_border = true; } catch (...) {}
        try { fast = AllowFastUpdates(session, 0); } catch (...) {}
        frame_event = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        latest = std::make_shared<Latest>();
        // A fila da captura guarda os quadros mais antigos e descarta os novos: cada quadro é retirado
        // na chegada, e só o último fica.
        pool.FrameArrived([latest = latest, event = frame_event](const wgc::Direct3D11CaptureFramePool& sender, auto&&) {
            auto frame = sender.TryGetNextFrame();
            if (!frame) return;
            ++latest->arrived;
            {
                std::lock_guard<std::mutex> lock(latest->mu);
                if (latest->frame) latest->frame.Close();
                latest->frame = frame;
            }
            SetEvent(event);
        });
        session.StartCapture();
        Log("captura iniciada: janela %dx%d, sem cursor %d, sem borda %d, sem limite de 60 quadros/s %d", pool_w, pool_h, no_cursor, no_border, fast);
        return true;
    }

    wgc::Direct3D11CaptureFrame TakeLatest() {
        std::lock_guard<std::mutex> lock(latest->mu);
        wgc::Direct3D11CaptureFrame frame = latest->frame;
        latest->frame = nullptr;
        return frame;
    }

    void DropFrames() {
        if (auto frame = TakeLatest()) frame.Close();
    }

    // Copia a área de cliente do quadro mais novo para a textura compartilhada e devolve onde ela está
    // na tela. Falso = sem quadro útil.
    bool TakeFrame(POINT& client_origin) {
        wgc::Direct3D11CaptureFrame frame = TakeLatest();
        if (!frame) return false;
        auto size = frame.ContentSize();
        if (size.Width <= 0 || size.Height <= 0) {
            frame.Close();
            return false;
        }
        if (size.Width != pool_w || size.Height != pool_h) {
            frame.Close();
            pool_w = size.Width;
            pool_h = size.Height;
            pool.Recreate(winrt_device, wgd::DirectXPixelFormat::B8G8R8A8UIntNormalized, 2, size);
            return false;
        }
        com_ptr<ID3D11Texture2D> texture;
        auto access = frame.Surface().as<::Windows::Graphics::DirectX::Direct3D11::IDirect3DDxgiInterfaceAccess>();
        winrt::check_hresult(access->GetInterface(IID_PPV_ARGS(texture.put())));
        D3D11_TEXTURE2D_DESC desc{};
        texture->GetDesc(&desc);
        // O quadro traz a janela inteira; a área de cliente começa depois da borda e do título.
        RECT bounds{};
        POINT origin{0, 0};
        if (FAILED(DwmGetWindowAttribute(target, DWMWA_EXTENDED_FRAME_BOUNDS, &bounds, sizeof(bounds)))) GetWindowRect(target, &bounds);
        ClientToScreen(target, &origin);
        LONG left = origin.x - bounds.left, top = origin.y - bounds.top;
        if (left < 0 || top < 0 || left + LONG(w) > std::min<LONG>(size.Width, desc.Width) || top + LONG(h) > std::min<LONG>(size.Height, desc.Height)) {
            if (!crop_logged) Log("quadro recusado: captura %dx%d, cliente %ux%u em %ld,%ld", size.Width, size.Height, w, h, left, top);
            crop_logged = true;
            frame.Close();
            return false;
        }
        client_origin = origin;
        D3D11_BOX box{UINT(left), UINT(top), 0, UINT(left) + w, UINT(top) + h, 1};
        ctx11->CopySubresourceRegion(shared11.get(), 0, 0, 0, 0, texture.get(), 0, &box);
        ctx11->Signal(shared_fence11.get(), ++shared_value);
        ctx11->Flush();
        frame.Close();
        queue->Wait(shared_fence.get(), shared_value);
        return true;
    }

    // ---------------------------------------------------------------- um quadro
    bool Frame() {
        const D3D12_RESOURCE_STATES kCommon = D3D12_RESOURCE_STATE_COMMON;
        const bool fg = frame_gen && generating;
        // Com geração de quadros a tela pertence à fila de tela: só ela desenha nos buffers da tela.
        const bool direct = !frame_gen;
        const UINT index = swap->GetCurrentBackBufferIndex();
        Tex screen;
        screen.res = back[index];
        screen.state = D3D12_RESOURCE_STATE_PRESENT;
        To(src, kRead);
        Run(kPrepare, pPrepare, color, 1.0f / nw, 1.0f / nh);

        // Movimento estimado da própria imagem: o jogo não entrega os vetores dele.
        Run(kLuma, pLuma, luma[0], 1.0f / luma[0].w, 1.0f / luma[0].h);
        for (int i = 1; i < levels; ++i) Run(kDown, pDown1 + i - 1, luma[i], 1.0f / luma[i].w, 1.0f / luma[i].h);
        const int last = levels - 1;
        if (!have_prev) Remember();  // primeiro quadro: o anterior é ele mesmo
        Run(kDiff, pDiff, diff, 0, 0, 0, 0, luma[last].w, luma[last].h);
        if (have_prev) {
            Run(kSearch, pSearch, mv[last], 1.0f / luma[last].w, 1.0f / luma[last].h, kStillBonus, kLengthCost, 0, 0, kSearchRadius);
            for (int i = last - 1; i >= 0; --i)
                Run(kRefine, pRefine0 + i, mv[i], 1.0f / luma[i].w, 1.0f / luma[i].h, kStillBonus, kLengthCost, luma[i + 1].w, luma[i + 1].h, i == 0);
            Run(kMedian, pMedian, median, 1.0f / luma[0].w, 1.0f / luma[0].h, kStillBonus, 0, luma[0].w, luma[0].h);
            Run(kFinish, pFinish, motion, float(nw) / luma[0].w, float(nh) / luma[0].h, kSceneCut, 0, luma[0].w, luma[0].h, block);
            Remember();
        } else {
            Run(kZero, pZeroMotion, motion);
        }
        To(diff, D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION from{diff.res.get(), D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX};
        D3D12_TEXTURE_COPY_LOCATION to{diff_read.get(), D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT};
        to.PlacedFootprint.Footprint = {DXGI_FORMAT_R32G32_FLOAT, 1, 1, 1, 256};
        list->CopyTextureRegion(&to, 0, 0, 0, &from, nullptr);
        To(diff, kNpsr);

        // atalho: o corte de cena medido neste quadro zera o movimento já, mas só reinicia o histórico do
        // modelo no quadro seguinte; ler a medida antes de rodar o modelo custaria mais uma ida à GPU.
        To(out, kUav);
        NgxResult result = Evaluate(!have_prev || last_diff > kSceneCut);
        if (result == kNgxCrashed) return NgxFail(kNgxEvaluate, result, "EvaluateFeature");

        // Com geração de quadros a imagem pronta fica guardada em `final`, não vai direto à tela.
        const int next = (newest + 1) % 3;
        Tex& ready = direct ? screen : final[next];
        To(color, kRead);
        To(out, kRead);
        To(ready, D3D12_RESOURCE_STATE_RENDER_TARGET);
        D3D12_CPU_DESCRIPTOR_HANDLE rtv = Rtv(direct ? int(index) : 3 + next);
        D3D12_VIEWPORT viewport{0, 0, float(w), float(h), 0, 1};
        D3D12_RECT scissor{0, 0, LONG(w), LONG(h)};
        const uint32_t constants[8] = {0, 0, 0, 0, (nw != w || nh != h) ? 1u : 0u, 0, 0, 0};
        list->OMSetRenderTargets(1, &rtv, FALSE, nullptr);
        list->RSSetViewports(1, &viewport);
        list->RSSetScissorRects(1, &scissor);
        list->SetPipelineState(pso[kCompose].get());
        list->SetGraphicsRootDescriptorTable(0, Gpu(pCompose, 0));
        list->SetGraphicsRootDescriptorTable(1, Gpu(pCompose, 4));
        list->SetGraphicsRoot32BitConstants(2, 8, constants, 0);
        list->IASetPrimitiveTopology(D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        list->DrawInstanced(3, 1, 0, 0);
        To(ready, direct ? D3D12_RESOURCE_STATE_PRESENT : kRead);
        To(color, kNpsr);
        To(out, kNpsr);
        To(src, kCommon);
        if (!direct) {  // o movimento deste quadro fica guardado: o próximo quadro reescreve `motion`
            To(motion, D3D12_RESOURCE_STATE_COPY_SOURCE);
            To(mkeep[next], D3D12_RESOURCE_STATE_COPY_DEST);
            list->CopyResource(mkeep[next].res.get(), motion.res.get());
            To(motion, kNpsr);
            To(mkeep[next], kRead);
        }

        LARGE_INTEGER submitted, finished;
        QueryPerformanceCounter(&submitted);
        const UINT64 work_done = Execute();
        // A GPU já trabalha neste quadro enquanto os quadros do par anterior vão à tela.
        while (have_pair && fence->GetCompletedValue() < work_done) {
            fence->SetEventOnCompletion(work_done, fence_event);
            const double wait_ms = std::clamp(next_tick - NowMs(), 0.0, 100.0);
            if (WaitForSingleObject(fence_event, DWORD(wait_ms)) == WAIT_OBJECT_0) continue;
            if (NowMs() - double(submitted.QuadPart) * tick_ms > 5000) break;
            if (!Tick()) return false;
        }
        if (!WaitFence(work_done, 5000)) return false;
        alloc->Reset();
        list->Reset(alloc.get(), nullptr);
        BindState();
        QueryPerformanceCounter(&finished);
        if (!NgxOk(result)) return Fail(kNgxEvaluate, result, "EvaluateFeature");
        void* data = nullptr;
        D3D12_RANGE range{0, 2 * sizeof(float)};
        if (SUCCEEDED(diff_read->Map(0, &range, &data))) {
            float measured[2];
            memcpy(measured, data, sizeof(measured));
            last_diff = measured[0];
            last_light = measured[1];
            D3D12_RANGE none{0, 0};
            diff_read->Unmap(0, &none);
        }
        have_prev = true;
        const double now = double(finished.QuadPart) * tick_ms;
        gpu_ms = now - double(submitted.QuadPart) * tick_ms;
        // Tempo médio entre dois quadros do modelo; uma pausa recomeça a medida.
        const double since = now - last_done;
        period_ms = since > 250 ? 0 : period_ms > 0 ? period_ms * 0.8 + since * 0.2 : since;
        last_done = now;
        if (direct) {
            if (!Show()) return false;
            ++presented;
            have_final = false;
        } else {
            // Num corte de cena o quadro gerado misturaria duas imagens sem relação.
            have_pair = fg && have_final && last_diff <= kSceneCut;
            newest = next;
            have_final = true;
            if (have_pair) {
                // O caminho até este quadro dura um período do modelo; no máximo 6 quadros por período.
                // Um pouco mais curto que o período: o caminho chega no quadro real antes do próximo par.
                pair_start = now;
                pair_ms = period_ms * 0.9;
                // O vsync dita o ritmo; o relógio só segura o limite de 6x e a tela que não bloqueia.
                tick_step = std::max(refresh_ms * 0.5, pair_ms / 6);
                next_tick = now;
            } else if (!Draw2(1)) {
                return false;
            }
        }
        // Só gera quando o modelo entrega menos do que o monitor mostra.
        if (frame_gen && period_ms > 0) {
            if (period_ms >= refresh_ms * 1.1) generating = true;
            else if (period_ms < refresh_ms * 1.03) generating = false;
        }
        return true;
    }

    // O quadro atual vira o "anterior" da próxima estimativa de movimento.
    void Remember() {
        for (int i = 0; i < levels; ++i) {
            To(luma[i], D3D12_RESOURCE_STATE_COPY_SOURCE);
            To(prev[i], D3D12_RESOURCE_STATE_COPY_DEST);
            list->CopyResource(prev[i].res.get(), luma[i].res.get());
            To(luma[i], kNpsr);
            To(prev[i], kNpsr);
        }
    }

    // ---------------------------------------------------------------- laço principal
    // Some com a janela e recomeça o histórico do modelo quando a imagem voltar.
    void Idle() {
        Hide();
        SetState(kWaiting);
        have_prev = have_final = have_pair = false;
        last_diff = 0;
    }

    void Pause() {
        Idle();
        DropFrames();
        WaitForSingleObject(stop, 100);
    }

    void Loop() {
        if (!InitGpu() || !InitNgx() || !InitOverlay() || !InitCapture()) return;
        ULONGLONG last_front = 0, last_frame = GetTickCount64(), second_start = last_frame, report_start = last_frame;
        LARGE_INTEGER frequency;
        QueryPerformanceFrequency(&frequency);
        tick_ms = 1000.0 / double(frequency.QuadPart);
        double second_ms = 0, report_ms = 0, report_gpu = 0;
        UINT second_frames = 0, second_shown = 0, report_frames = 0, report_shown = 0, report_made = 0;
        DWM_TIMING_INFO timing{};
        timing.cbSize = sizeof(timing);
        if (SUCCEEDED(DwmGetCompositionTimingInfo(nullptr, &timing)) && timing.qpcRefreshPeriod) refresh_ms = double(timing.qpcRefreshPeriod) * tick_ms;
        Log("geração de quadros %s, monitor a %.0f Hz", frame_gen ? "ligada" : "desligada", 1000.0 / refresh_ms);

        while (WaitForSingleObject(stop, 0) != WAIT_OBJECT_0) {
            MSG message;
            while (PeekMessageW(&message, nullptr, 0, 0, PM_REMOVE)) DispatchMessageW(&message);
            if (!IsWindow(target)) {
                Log("a janela do jogo fechou");
                Hide();
                SetState(kGameClosed);
                return;
            }
            RECT client{};
            POINT origin{0, 0};
            bool usable = !IsIconic(target) && GetClientRect(target, &client) && ClientToScreen(target, &origin);
            UINT width = UINT(client.right) & ~1u, height = UINT(client.bottom) & ~1u;
            if (!usable || width < 200 || height < 150) {
                Pause();
                continue;
            }
            if (width != w || height != h) {
                Hide();
                if (!Resize(width, height)) return;
                DropFrames();  // capturados com o tamanho antigo
                last_frame = GetTickCount64();
            }
            // Só com o próprio jogo em foco: um diálogo dele ficaria escondido atrás da janela do Astral.
            ULONGLONG now = GetTickCount64();
            if (GetForegroundWindow() == target) last_front = now;
            if (now - last_front > 200) {
                Pause();
                last_frame = GetTickCount64();
                continue;
            }
            // Sem quadro novo há um segundo: a imagem antiga não pode ficar parada por cima do jogo.
            if (now - last_frame > 1000) {
                HRESULT lost = FAILED(dev->GetDeviceRemovedReason()) ? dev->GetDeviceRemovedReason() : dev11->GetDeviceRemovedReason();
                if (FAILED(lost)) {
                    Fail(kGpuLost, lost, "dispositivo removido");
                    return;
                }
                Idle();
            }

            HANDLE handles[2] = {frame_event, stop};
            const DWORD wait_ms = have_pair ? DWORD(std::clamp(next_tick - NowMs(), 0.0, 100.0)) : 100;
            if (MsgWaitForMultipleObjects(2, handles, FALSE, wait_ms, QS_ALLINPUT) != WAIT_OBJECT_0) {
                if (!Tick()) return;  // sem quadro novo do jogo, o par atual continua indo à tela
                continue;
            }
            if (!TakeFrame(origin)) continue;
            LARGE_INTEGER before, after;
            QueryPerformanceCounter(&before);
            if (!Frame()) return;
            QueryPerformanceCounter(&after);
            last_frame = GetTickCount64();
            // Captura preta (tela de carregamento ou captura bloqueada): o jogo fica à mostra como está.
            if (last_light < kBlack) {
                Idle();
                continue;
            }
            RECT rect{origin.x, origin.y, origin.x + LONG(w), origin.y + LONG(h)};
            Place(rect);

            if (GetTickCount64() - second_start > 2000) {  // voltou de uma espera: a contagem recomeça
                second_start = report_start = GetTickCount64();
                second_ms = report_ms = report_gpu = 0;
                second_frames = second_shown = report_frames = report_shown = report_made = 0;
                latest->arrived = 0;
            }
            const double frame_ms = double(after.QuadPart - before.QuadPart) * tick_ms;
            second_ms += frame_ms;
            report_ms += frame_ms;
            report_gpu += gpu_ms;
            ++second_frames;
            ++report_frames;
            second_shown += presented;
            report_shown += presented;
            report_made += made;
            presented = made = 0;
            if (GetTickCount64() - report_start >= 5000) {
                // Mostra onde o tempo vai: "GPU" alto com poucos quadros do modelo = a placa não dá conta dos dois.
                const double seconds = double(GetTickCount64() - report_start) / 1000.0;
                Log("desempenho: %.0f quadros capturados/s, %.0f do modelo/s, %.0f mostrados/s (%.0f gerados), %.1f ms por quadro (GPU %.1f)",
                    latest->arrived.exchange(0) / seconds, report_frames / seconds, report_shown / seconds,
                    report_made / seconds, report_ms / report_frames, report_gpu / report_frames);
                report_start = GetTickCount64();
                report_ms = report_gpu = 0;
                report_frames = report_shown = report_made = 0;
            }
            std::lock_guard<std::mutex> lock(g_status_mu);
            g_status.state = kRunning;
            ++g_status.frames;
            ULONGLONG elapsed = GetTickCount64() - second_start;
            if (elapsed >= 1000) {
                g_status.fps = second_shown * 1000.0f / elapsed;
                g_status.frame_ms = float(second_ms / second_frames);
                second_start += elapsed;
                second_ms = 0;
                second_frames = second_shown = 0;
            }
        }
    }

    void Shutdown() {
        if (busy2) Settle2();
        RestoreDriverForeground();  // com os módulos do driver ainda carregados
        if (overlay) ShowWindow(overlay, SW_HIDE);
        try {
            if (session) session.Close();
            if (pool) pool.Close();
        } catch (...) {}
        if (latest) DropFrames();
        session = nullptr;
        pool = nullptr;
        item = nullptr;
        winrt_device = nullptr;
        if (queue && fence && fence->GetCompletedValue() != UINT64_MAX) {
            queue->Signal(fence.get(), ++fence_value);
            fence->SetEventOnCompletion(fence_value, fence_event);
            WaitForSingleObject(fence_event, 5000);
        }
        ReleaseFeature();
        if (!poisoned && ngx_ready && ngx.shutdown) {
            NgxResult result = CallShutdown(ngx, dev.get());
            Log("Shutdown1: 0x%08X", result);
            if (result == kNgxCrashed) NgxFail(kInternal, result, "Shutdown1");
        }
        if (poisoned) return;  // o runtime falhou ao encerrar: nada mais é liberado
        swap = nullptr;
        visual = nullptr;
        dcomp_target = nullptr;
        dcomp = nullptr;
        if (overlay) DestroyWindow(overlay);
        UnregisterClassW(kOverlayClass, reinterpret_cast<HINSTANCE>(&__ImageBase));
        if (frame_event) CloseHandle(frame_event);
        if (fence_event) CloseHandle(fence_event);
    }
};

// ------------------------------------------------------------------------------------------------
// Thread do motor
// ------------------------------------------------------------------------------------------------
struct Config {
    std::wstring runtime_path, data_dir;
    HWND target = nullptr;
    int scale = 100, preset = 0;
    bool frame_gen = false;
    int kind = 0;
};
Config g_config;
HANDLE g_thread = nullptr, g_stop = nullptr;
std::mutex g_api_mu;

// Uma falha nativa fora das chamadas ao runtime (driver, captura) também vira estado de erro. As exceções
// de C++ (0xE06D7363) seguem para os catch de RunEngine.
__declspec(noinline) void GuardedLoop(Engine* engine) {
    __try {
        engine->Loop();
    } __except (GetExceptionCode() == 0xE06D7363 ? EXCEPTION_CONTINUE_SEARCH : EXCEPTION_EXECUTE_HANDLER) {
        engine->poisoned = true;
        Fail(kInternal, GetExceptionCode(), "falha nativa");
    }
}

void RunEngine() {
    // Coordenadas em pixels reais, qualquer que seja a escala de tela do Windows.
    SetThreadDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    // O apartamento COM fica vivo até o processo sair: sem isso o Windows descarrega o código da captura
    // com threads dele ainda rodando, e a próxima ligada (ou a parada) derruba o Astral.
    static CO_MTA_USAGE_COOKIE mta = nullptr;
    if (!mta) CoIncrementMTAUsage(&mta);

    SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_HIGHEST);  // acorda na hora em que o quadro chega

    Engine* engine = new Engine();
    engine->runtime_path = g_config.runtime_path;
    engine->data_dir = g_config.data_dir;
    engine->target = g_config.target;
    engine->scale = g_config.scale;
    engine->preset = g_config.preset;
    engine->frame_gen = g_config.frame_gen;
    engine->kind = g_config.kind;
    engine->stop = g_stop;
    try {
        GuardedLoop(engine);
    } catch (const winrt::hresult_error& error) {
        Fail(kCapture, error.code(), winrt::to_string(error.message()).c_str());
    } catch (...) {
        Fail(kInternal, 0, "exceção C++");
    }
    if (engine->poisoned) {
        g_front = nullptr;
        if (engine->overlay) ShowWindow(engine->overlay, SW_HIDE);
        Log("motor abandonado depois de falha nativa: nada foi liberado");
    } else {
        engine->Shutdown();
        if (!engine->poisoned) {
            Params* params = engine->params;
            HMODULE runtime = engine->ngx.dll;
            delete engine;  // solta os objetos da GPU antes de descarregar o runtime
            if (runtime) FreeLibrary(runtime);
            delete params;  // o runtime guarda este ponteiro enquanto está carregado
        }
    }
    {
        std::lock_guard<std::mutex> lock(g_status_mu);
        if (g_status.state == kStarting || g_status.state == kRunning || g_status.state == kWaiting) g_status.state = kStopped;
    }
    Log("motor parado");
}

DWORD WINAPI EngineThread(void*) {
    __try {
        RunEngine();
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        Fail(kInternal, GetExceptionCode(), "falha nativa");
    }
    return 0;
}

}  // namespace

extern "C" {

__declspec(dllexport) int __cdecl av_start(const wchar_t* runtime_dll, const wchar_t* data_dir, void* hwnd, int scale_pct, int preset, int frame_gen, int kind) {
    std::lock_guard<std::mutex> lock(g_api_mu);
    if (g_thread) {
        // Uma falha ou o fechamento do jogo aparece no estado antes de a thread terminar de liberar tudo.
        int state;
        {
            std::lock_guard<std::mutex> status_lock(g_status_mu);
            state = g_status.state;
        }
        bool ending = state == kFailed || state == kGameClosed || state == kStopped;
        if (WaitForSingleObject(g_thread, ending ? 10000 : 0) == WAIT_TIMEOUT) return 1;
        CloseHandle(g_thread);
        g_thread = nullptr;
    }
    if (!runtime_dll || !data_dir || !IsWindow(static_cast<HWND>(hwnd)) || scale_pct < 25 || scale_pct > 100 || preset < 0 || preset > 15 || kind < 0 || kind > 1) return 2;
    g_config = Config{runtime_dll, data_dir, static_cast<HWND>(hwnd), scale_pct, preset, frame_gen != 0, kind};
    if (g_log) fclose(g_log);
    // O registro da sessão anterior fica guardado: é ele que mostra o que aconteceu num teste já encerrado.
    MoveFileExW((g_config.data_dir + L"\\dlss5_live.log").c_str(), (g_config.data_dir + L"\\dlss5_live.anterior.log").c_str(), MOVEFILE_REPLACE_EXISTING);
    g_log = _wfsopen((g_config.data_dir + L"\\dlss5_live.log").c_str(), L"w", _SH_DENYWR);
    Log("início: janela %p, %s, escala %d%%, preset %d", hwnd, kind == 1 ? "DLSS 4.5" : "DLSS 5", scale_pct, preset);
    if (!g_stop) g_stop = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    ResetEvent(g_stop);
    {
        std::lock_guard<std::mutex> status_lock(g_status_mu);
        g_status = AvStatus{};
        g_status.state = kStarting;
    }
    g_thread = CreateThread(nullptr, 0, EngineThread, nullptr, 0, nullptr);
    if (!g_thread) {
        SetState(kStopped);
        return 2;
    }
    return 0;
}

__declspec(dllexport) void __cdecl av_stop(void) {
    std::lock_guard<std::mutex> lock(g_api_mu);
    if (!g_thread) return;
    SetEvent(g_stop);
    // A criação do modelo pode segurar a thread por até 30 s.
    if (WaitForSingleObject(g_thread, 40000) != WAIT_OBJECT_0) return;
    CloseHandle(g_thread);
    g_thread = nullptr;
}

__declspec(dllexport) void __cdecl av_status(AvStatus* out) {
    if (!out) return;
    std::lock_guard<std::mutex> lock(g_status_mu);
    *out = g_status;
}

}  // extern "C"
