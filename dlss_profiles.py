"""Perfis experimentais do documento fornecido; não instalam DLSS nem validam suporte no jogo."""

PRESETS = {
    "pvp": "[DLSS] PvP: qualidade do jogo, FG desligado (menor atraso)",
    "balanced": "[DLSS] Equilibrado: qualidade do jogo, FG 2x",
    "pve": "[DLSS] PvE: qualidade do jogo, FG 4x",
    "mass": "[DLSS] Combate em massa: distância 2x, FG desligado",
    "high_mass": "[DLSS] Qualidade Alta + Combate em massa (visão 10x, FG até 6x)",
    "dlss45_recommended": "[DLSS 4.5] Recomendado (K/M/L por modo, FG 2x)",
    "ultra_dlss": "[DLSS 4.5] Quality (66%, Transformer M, FG 3x — anti-ghosting)",
    "dlss310_dlaa": "[DLSS 4.5] DLAA (nativo 100%, Transformer K, FG off)",
    "dlss310_quality_k": "[DLSS 4.5] Quality (66%, Transformer K — nitidez máxima, FG 2x)",
    "dlss310_balanced_m": "[DLSS 4.5] Balanced (58%, Transformer M, FG 2x)",
    "dlss310_perf_m": "[DLSS 4.5] Performance (50%, Transformer M, FG 3x)",
    "dlss310_ultra_l": "[DLSS 4.5] Ultra Perf (33%, Transformer L — 4K, FG 4x)",
    "fsr_native": "[FSR 3.1] Native AA (100%, nitidez limpa)",
    "fsr_quality": "[FSR 3.1] Quality (66%, nitidez limpa)",
    "fsr_quality_fg": "[FSR 3.1] Quality + FI 2x",
    "fsr_balanced_fg": "[FSR 3.1] Balanced + FI 2x",
    "fsr_perf_fg": "[FSR 3.1] Performance + FI 2x",
    "fsr_ultra_fg": "[FSR 3.1] Ultra Performance + FI 2x",
    "fsr4_native": "[FSR 4] Native AA (100%, nitidez adaptativa)",
    "fsr4_quality": "[FSR 4] Quality (66%, nitidez adaptativa)",
    "fsr4_quality_fg": "[FSR 4] Quality + FI 2x",
    "fsr_dlssfg_2x": "[FSR + DLSS FG] FSR Quality + DLSS FG 2x",
    "fsr_dlssfg_3x": "[FSR + DLSS FG] FSR Quality + DLSS FG 3x",
    "fsr_dlssfg_4x": "[FSR + DLSS FG] FSR Quality + DLSS FG 4x",
    "fsr_dlssfg_5x": "[FSR + DLSS FG] FSR Quality + DLSS FG 5x",
    "fsr_dlssfg_6x": "[FSR + DLSS FG] FSR Quality + DLSS FG 6x",
    "dlss_cnn_dlaa": "[DLSS] CNN DLAA (nativo 100%, modelo E, FG off)",
    "dlss_cnn_quality": "[DLSS] CNN Quality (66%, modelo E, FG 2x)",
    "fsr4_balanced": "[FSR 4] Balanced (58%, equilíbrio FPS/nitidez)",
    "fsr4_perf": "[FSR 4] Performance (50%, alto FPS)",
}
FSR_QUALITY_MODES = {"dlaa": "0", "quality": "1", "balanced": "2", "performance": "3", "ultra": "4"}
FSR_SHARPNESS_BY_MODE = {"game": "0.25", "dlaa": "0.20", "quality": "0.25", "balanced": "0.30",
                         "performance": "0.35", "ultra": "0.40"}
FSR_STABILITY_SETTINGS = [
    "r.FidelityFX.FSR.ForceVertexDeformationOutputsVelocity=1",
    "r.FidelityFX.FSR.AdjustMipBias=1",
    "r.FidelityFX.FSR.HistoryFormat=0",
    "r.FidelityFX.FSR.AutoExposure=0",
    "r.FidelityFX.FSR.CreateReactiveMask=1",
    "r.FidelityFX.FSR.ReactiveMaskTranslucencyBias=1.0",
    "r.FidelityFX.FSR.ReactiveHistoryTranslucencyBias=0.5",
    "r.FidelityFX.FSR.ReactiveMaskPreDOFTranslucencyScale=1.0",
    "r.FidelityFX.FSR.ReactiveMaskRoughnessScale=0.15",
    "r.FidelityFX.FSR.DeDither=2",
    "r.FidelityFX.CAS=0",
    "r.Tonemapper.Sharpen=0",
]
DLSS_CNN_DEFAULTS = {
    "dlss_cnn_dlaa": ("dlaa", 5, 0),
    "dlss_cnn_quality": ("quality", 5, 1),
}
RECOMMENDED_MODEL = -2


def resolve_sr_model(config: dict) -> int:
    if config["model"] != RECOMMENDED_MODEL:
        return config["model"]
    return {"game": -1, "performance": 13, "ultra": 12}.get(config["mode"], 11)


DLSS310_DEFAULTS = {
    "dlss45_recommended": ("quality", RECOMMENDED_MODEL, 1),
    "ultra_dlss": ("quality", 13, 2),
    "dlss310_dlaa": ("dlaa", 11, 0),
    "dlss310_quality_k": ("quality", 11, 1),
    "dlss310_balanced_m": ("balanced", 13, 1),
    "dlss310_perf_m": ("performance", 13, 2),
    "dlss310_ultra_l": ("ultra", 12, 3),
}
FSR_DEFAULTS = {
    "fsr_native": ("dlaa", 0),
    "fsr_quality": ("quality", 0),
    "fsr_quality_fg": ("quality", 1),
    "fsr_balanced_fg": ("balanced", 1),
    "fsr_perf_fg": ("performance", 1),
    "fsr_ultra_fg": ("ultra", 1),
    "fsr4_native": ("dlaa", 0),
    "fsr4_quality": ("quality", 0),
    "fsr4_balanced": ("balanced", 0),
    "fsr4_perf": ("performance", 0),
    "fsr4_quality_fg": ("quality", 1),
    "fsr_dlssfg_2x": ("quality", 1),
    "fsr_dlssfg_3x": ("quality", 2),
    "fsr_dlssfg_4x": ("quality", 3),
    "fsr_dlssfg_5x": ("quality", 4),
    "fsr_dlssfg_6x": ("quality", 5),
}
FSR_DLSSFG_PRESETS = {f"fsr_dlssfg_{n}x" for n in range(2, 7)}
FSR4_PRESETS = {"fsr4_native", "fsr4_quality", "fsr4_balanced", "fsr4_perf", "fsr4_quality_fg"}

FAMILY_PRESET_KEYS = {
    "dlss": ("dlss_cnn_quality", "dlss_cnn_dlaa", "pvp", "balanced", "pve", "mass", "high_mass"),
    "dlss45": ("dlss45_recommended", "dlss310_quality_k", "ultra_dlss", "dlss310_dlaa", "dlss310_balanced_m", "dlss310_perf_m", "dlss310_ultra_l"),
    "fsr": ("fsr4_quality", "fsr4_native", "fsr4_balanced", "fsr4_perf", "fsr_quality", "fsr_native"),
}
CNN_MODEL_CODES = (-1, 0, 1, 2, 3, 4, 5, 6, 7)
TRANSFORMER_MODEL_CODES = (RECOMMENDED_MODEL, -1, 0, 10, 11, 12, 13, 14, 15)


def preset_family(profile: str) -> str:
    if profile in FSR_DEFAULTS:
        return "fsr"
    if profile in DLSS310_DEFAULTS:
        return "dlss45"
    return "dlss"
MODE_LABELS = {
    "game": "Qualidade escolhida no jogo",
    "dlaa": "DLAA / nativo (100%)",
    "quality": "Quality (66,67%)",
    "balanced": "Balanced (58%)",
    "performance": "Performance (50%)",
    "ultra": "Ultra Performance (33,33%)",
}
MODE_SCALES = {"dlaa": "100", "quality": "66.6667", "balanced": "58",
               "performance": "50", "ultra": "33.3333"}
MODELS = {
    RECOMMENDED_MODEL: "Recomendado (K/M/L por modo)",
    -1: "Jogo / NVIDIA App",
    0: "Automático",
    1: "A (legado)",
    2: "B (legado)",
    3: "C (legado)",
    4: "D (legado)",
    5: "E (legado)",
    6: "F (legado)",
    7: "G (legado)",
    8: "H (reservado)",
    9: "I (reservado)",
    10: "J",
    11: "K",
    12: "L",
    13: "M",
    14: "N (reservado)",
    15: "O (reservado)",
}


def preset_letter(code: int) -> str | None:
    if 1 <= code <= 15:
        return "ABCDEFGHIJKLMNO"[code - 1]
    return None


def dlss_settings_lines(config: dict) -> list[str]:
    """Gera [/Script/DLSS.DLSSSettings] para o plugin UE 5.3 (OTA + presets por modo K/M/L)."""
    raw_model = config["model"]
    out = [
        "bEnableDLSSD3D12=True",
        "bAllowOTAUpdate=True",
    ]
    if raw_model == RECOMMENDED_MODEL:
        out += [
            "DLAAPreset=K",
            "DLSSQualityPreset=K",
            "DLSSBalancedPreset=K",
            "DLSSPerformancePreset=M",
            "DLSSUltraPerformancePreset=L",
        ]
    else:
        letter = preset_letter(resolve_sr_model(config))
        if letter is not None:
            out += [
                f"DLAAPreset={letter}",
                f"DLSSQualityPreset={letter}",
                f"DLSSBalancedPreset={letter}",
                f"DLSSPerformancePreset={letter}",
                f"DLSSUltraPerformancePreset={letter}",
            ]
    return out
DISTANCES = (None, 2, 3, 5, 10)
FG_PROVIDERS = {
    "none": "Desligado",
    "dlss": "DLSS FG (NVIDIA)",
    "fsr": "FSR Frame Generation (AMD FI 2x)",
}
HIGH_MASS_PROFILE = "4- High/Astral Shadows/Lumen OFF/Astral Clouds/TSR (Recommended)"
HIGH_MASS_SETTINGS = """r.Nanite=1
r.Shadow.Virtual.Enable=1
r.Shadow.Virtual.Cache=1
r.ShadowQuality=5
r.Shadow.Virtual.SMRT.RayCountDirectional=8
r.Shadow.Virtual.SMRT.RayCountLocal=8
r.Shadow.Virtual.SMRT.SamplesPerRayDirectional=4
r.Shadow.Virtual.SMRT.SamplesPerRayLocal=4
r.SkeletalMeshLODBias=0
r.StaticMeshLODDistanceScale=0.5
foliage.LODDistanceScale=2
foliage.CullDistanceScale=2
grass.CullDistanceScale=2
foliage.DensityScale=1
grass.DensityScale=1
r.AllowOcclusionQueries=1
r.HZBOcclusion=1
r.EmitterSpawnRateScale=1
r.MaxAnisotropy=16
t.MaxFPS=0""".splitlines()
MASS_SETTINGS = """r.SkeletalMeshLODBias=0
r.SkeletalMeshLODRadiusScale=1.0
r.StaticMeshLODDistanceScale=1
r.SkeletalMesh.UseLODs=1
r.AllowOcclusionQueries=1
r.HZBOcclusion=1
r.ParallelInitViews=1
r.Nanite=1
r.Nanite.MaxPixelsPerEdge=2
r.Nanite.ViewMeshLODBias.Enable=0
foliage.ForceLOD=-1
foliage.LODDistanceScale=1.0
foliage.CullDistanceScale=0.75
foliage.DensityScale=0.90
grass.DensityScale=0.85
grass.CullDistanceScale=0.75
r.Velocity.EnableLandscapeGrass=1
r.MaxAnisotropy=16
r.ShadowQuality=2
r.Shadow.DistanceScale=0.65
r.Shadow.MaxResolution=1024
r.Shadow.RadiusThreshold=0.05
r.ContactShadows=0
r.Lumen.DiffuseIndirect.Allow=0
r.Lumen.Reflections.Allow=0
r.SSR.Quality=0
r.DistanceFieldAO=0
r.AmbientOcclusionLevels=0
r.EmitterSpawnRateScale=1
r.VolumetricFog=0
r.VolumetricCloud=0
r.LightShaftQuality=0
r.MotionBlurQuality=0
r.DepthOfFieldQuality=0
r.LensFlareQuality=0
r.SceneColorFringeQuality=0
r.BloomQuality=1
r.Tonemapper.Sharpen=0.5
r.EyeAdaptationQuality=2
r.OneFrameThreadLag=0
r.FinishCurrentFrame=0
r.GTSyncType=1
r.RHICmdBypass=0
RHI.SyncInterval=0
t.AllowFrameRateSmoothing=0
t.MaxFPS=0""".splitlines()


def resolve_fg(config: dict) -> str:
    """Resolve o provedor de Frame Generation (compatível com estados antigos sem 'fg')."""
    explicit = None
    if "fg" in config:
        explicit = config["fg"]
        if not isinstance(explicit, str) or explicit not in FG_PROVIDERS:
            raise ValueError("Provedor de Frame Generation inválido: escolha Desligado, DLSS FG ou FSR FG.")
    frames = config.get("frames", 0)
    if not frames:
        return "none"
    if explicit and explicit != "none":
        return explicit
    return "fsr" if config.get("profile") in FSR_DEFAULTS else "dlss"


def defaults(profile: str) -> dict:
    if profile not in PRESETS:
        raise ValueError("Perfil DLSS desconhecido.")
    if profile in DLSS_CNN_DEFAULTS:
        mode, model, frames = DLSS_CNN_DEFAULTS[profile]
        return {"profile": profile, "mode": mode, "model": model, "frames": frames,
                "fg": "dlss" if frames else "none", "distance": None}
    if profile in DLSS310_DEFAULTS:
        mode, model, frames = DLSS310_DEFAULTS[profile]
        return {"profile": profile, "mode": mode, "model": model, "frames": frames,
                "fg": "dlss" if frames else "none", "distance": None}
    if profile in FSR_DEFAULTS:
        mode, frames = FSR_DEFAULTS[profile]
        fg = "dlss" if profile in FSR_DLSSFG_PRESETS else ("fsr" if frames else "none")
        return {"profile": profile, "mode": mode, "model": -1, "frames": frames,
                "fg": fg, "distance": None}
    frames = {"pvp": 0, "balanced": 1, "pve": 3, "mass": 0, "high_mass": 5}[profile]
    return {"profile": profile,
            "mode": "game", "model": -1,
            "frames": frames,
            "fg": "dlss" if frames else "none",
            "distance": {"mass": 2, "high_mass": 10}.get(profile)}


# Somente parâmetros de qualidade controlados pelo menu gráfico.
NATIVE_KEYS = {
    "r.ngx.dlss.preset", "r.ngx.dlss.enable", "r.ngx.dlss.quality", "r.screenpercentage",
    "r.streamline.dlssg.enable", "r.streamline.dlssg.framestogenerate",
    "t.streamline.reflex.mode", "r.dynamicres.operationmode", "r.vsync",
    "r.viewdistancescale", "r.skeletalmeshlodbias", "r.staticmeshloddistancescale",
    "r.fidelityfx.fsr.enabled", "r.xess.enabled", "r.antialiasingmethod",
    "r.temporalaa.upsampling", "r.fidelityfx.fi.enabled",
}
NATIVE_PRESETS = {"dlaapreset", "dlssqualitypreset", "dlssbalancedpreset",
                  "dlssperformancepreset", "dlssultraperformancepreset"}


LIVE_CPU = {
    "normal": (),
    "eco": ("r.ViewDistanceScale=1", "r.SkeletalMeshLODBias=1", "r.StaticMeshLODDistanceScale=1.5"),
    "extreme": ("r.ViewDistanceScale=0.4", "r.SkeletalMeshLODBias=2", "r.StaticMeshLODDistanceScale=2"),
}


def live_lines(config: dict) -> list[str]:
    cpu = config["cpu"]
    reflex = config.get("reflex")
    sharp = config.get("sharpness")
    if (not isinstance(cpu, str) or cpu not in LIVE_CPU or type(reflex) is not int
            or reflex not in (0, 1, 3) or type(sharp) is not int or sharp not in range(0, 101, 5)):
        raise ValueError("Ajustes F8 inválidos.")
    if not reflex and config["frames"]:
        raise ValueError("Ative Reflex para usar Frame Generation.")
    return [f"t.Streamline.Reflex.Mode={reflex}", f"r.Tonemapper.Sharpen={sharp / 100:g}", *LIVE_CPU[cpu]]


def lines(config: dict) -> dict[str, list[str]]:
    if not isinstance(config, dict):
        raise ValueError("Configuração DLSS inválida.")
    profile, mode = config.get("profile"), config.get("mode")
    model, frames, distance = config.get("model"), config.get("frames"), config.get("distance")
    if (not isinstance(profile, str) or profile not in PRESETS
            or not isinstance(mode, str) or mode not in MODE_LABELS
            or type(model) is not int or model not in MODELS
            or type(frames) is not int or not 0 <= frames <= 5
            or "distance" not in config
            or (distance is not None and (type(distance) is not int or distance not in DISTANCES))):
        raise ValueError("Configuração DLSS inválida: escolha um dos valores do menu 8.")
    fg = resolve_fg(config)
    dlss_fg_on = (fg == "dlss")
    fsr_fg_on = (fg == "fsr")
    dlss_frames = frames if frames else 1
    if profile in FSR_DEFAULTS:
        sharp = FSR_SHARPNESS_BY_MODE.get(mode, "0.25")
        system = [
            "r.FidelityFX.FSR.Enabled=1",
            f"r.FidelityFX.FSR.Sharpness={sharp}",
            f"r.FidelityFX.FI.Enabled={int(fsr_fg_on)}",
            "r.FidelityFX.FI.UIMode=1",
            "r.FidelityFX.FI.AllowAsyncWorkloads=0",
            "r.NGX.DLSS.Enable=0",
            f"r.Streamline.DLSSG.Enable={int(dlss_fg_on)}",
            "r.XeSS.Enabled=0",
            "r.VSync=0",
            "r.DynamicRes.OperationMode=0",
            *FSR_STABILITY_SETTINGS,
        ]
        if dlss_fg_on:
            system += [
                "r.NGX.Enable=1",
                f"r.Streamline.DLSSG.FramesToGenerate={dlss_frames}",
                "t.Streamline.Reflex.Mode=1",
            ]
        if profile in FSR4_PRESETS:
            system += [
                "r.FidelityFX.FSR4.Enabled=1",
                "r.FidelityFX.FSR4.AutoExposure=0",
                "r.FidelityFX.FSR4.HistoryFormat=0",
                f"r.FidelityFX.FSR4.Sharpness={sharp}",
            ]
        if mode != "game":
            system.append(f"r.FidelityFX.FSR.QualityMode={FSR_QUALITY_MODES[mode]}")
            system.append(f"r.ScreenPercentage={MODE_SCALES[mode]}")
        if distance is not None:
            system.append(f"r.ViewDistanceScale={distance}")
        result = {"SystemSettings": system}
        if dlss_fg_on:
            result["/Script/StreamlineRHI.StreamlineSettings"] = ["bAllowOTAUpdate=True"]
        return result
    system = list(MASS_SETTINGS) if profile == "mass" else []
    if profile == "high_mass":
        system.extend(HIGH_MASS_SETTINGS)
    system += ["r.NGX.Enable=1", "r.NGX.DLSS.Enable=1",
               "r.NGX.DLSS.AutoExposure=1", "r.NGX.DLSS.DilateMotionVectors=1",
               f"r.Streamline.DLSSG.Enable={int(dlss_fg_on)}",
               f"r.FidelityFX.FI.Enabled={int(fsr_fg_on)}",
               "r.FidelityFX.FSR.Enabled=0", "r.XeSS.Enabled=0",
               "t.Streamline.Reflex.Mode=1", "r.VSync=0", "r.DynamicRes.OperationMode=0"]
    if fsr_fg_on:
        system += ["r.FidelityFX.FI.UIMode=1", "r.FidelityFX.FI.AllowAsyncWorkloads=0"]
    raw_model = model
    model = resolve_sr_model(config)
    if model != -1:
        system.append(f"r.NGX.DLSS.Preset={model}")
    if mode != "game":
        system.append(f"r.ScreenPercentage={MODE_SCALES[mode]}")
    if dlss_fg_on:
        system.append(f"r.Streamline.DLSSG.FramesToGenerate={dlss_frames}")
    if distance is not None:
        system.append(f"r.ViewDistanceScale={distance}")
    if "cpu" in config:
        overrides = live_lines(config)
        keys = {line.partition("=")[0] for line in overrides}
        system = [line for line in system if line.partition("=")[0] not in keys] + overrides
    result = {"SystemSettings": system}
    if profile in DLSS310_DEFAULTS or raw_model == RECOMMENDED_MODEL or model >= 10:
        result["/Script/DLSS.DLSSSettings"] = dlss_settings_lines(config)
        result["/Script/StreamlineRHI.StreamlineSettings"] = ["bAllowOTAUpdate=True"]
    if profile in ("mass", "high_mass"):
        result["/Script/Engine.Engine"] = ["bSmoothFrameRate=False", "bUseFixedFrameRate=False"]
    return result
