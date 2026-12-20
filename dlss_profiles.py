"""Perfis experimentais do documento fornecido; não instalam DLSS nem validam suporte no jogo."""

PRESETS = {
    "pvp": "PvP: qualidade pelo jogo, FG desligado",
    "balanced": "Equilíbrio: qualidade pelo jogo, FG 2x",
    "pve": "PvE: qualidade pelo jogo, FG 4x",
    "mass": "Mass Combat: distância 2x, FG desligado",
    "high_mass": "High Astral + Mass Combat: distância 10x, vegetação muito alta, FG até 6x",
    "ultra_dlss": "Ultra Realistic DLSS (310.6): Quality, modelo M, Ray Recon, FG 3x",
    "dlss310_dlaa": "DLSS 4.5 (310.6) DLAA: nativo 100%, modelo K, Ray Recon, FG off",
    "dlss310_quality_k": "DLSS 4.5 (310.6) Quality (K): 66,67%, modelo K, Ray Recon, FG 2x",
    "dlss310_balanced_m": "DLSS 4.5 (310.6) Balanced (M): 58%, modelo M, FG 2x",
    "dlss310_perf_m": "DLSS 4.5 (310.6) Performance (M): 50%, modelo M, FG 3x",
    "dlss310_ultra_l": "DLSS 4.5 (310.6) Ultra Perf (L): 33,33%, modelo L, FG 4x",
    "fsr_native": "FSR 3/4 Native AA: nativo 100%, estabilidade AMD, FG off",
    "fsr_quality": "FSR 3/4 Quality: 66,67%, estabilidade AMD, FG off",
    "fsr_quality_fg": "FSR 3/4 Quality + FG: 66,67%, estabilidade AMD + FSR FI 2x",
    "fsr_balanced_fg": "FSR 3/4 Balanced + FG: 58%, estabilidade AMD + FSR FI 2x",
    "fsr_perf_fg": "FSR 3/4 Performance + FG: 50%, estabilidade AMD + FSR FI 2x",
    "fsr_ultra_fg": "FSR 3/4 Ultra Performance + FG: 33,33%, estabilidade AMD + FSR FI 2x",
}
FSR_QUALITY_MODES = {"dlaa": "0", "quality": "1", "balanced": "2", "performance": "3", "ultra": "4"}
FSR_STABILITY_SETTINGS = [
    "r.FidelityFX.FSR.ForceVertexDeformationOutputsVelocity=1",
    "r.FidelityFX.FSR.AdjustMipBias=1",
    "r.FidelityFX.FSR.HistoryFormat=0",
    "r.FidelityFX.FSR.AutoExposure=0",
    "r.FidelityFX.FSR.CreateReactiveMask=1",
    "r.FidelityFX.FSR.DeDither=2",
]
DLSS310_DEFAULTS = {
    "ultra_dlss": ("quality", 13, 2),
    "dlss310_dlaa": ("dlaa", 11, 0),
    "dlss310_quality_k": ("quality", 11, 1),
    "dlss310_balanced_m": ("balanced", 13, 1),
    "dlss310_perf_m": ("performance", 13, 2),
    "dlss310_ultra_l": ("ultra", 12, 3),
}
DLSS310_RAY_RECON = {"ultra_dlss", "dlss310_dlaa", "dlss310_quality_k"}
FSR_DEFAULTS = {
    "fsr_native": ("dlaa", 0),
    "fsr_quality": ("quality", 0),
    "fsr_quality_fg": ("quality", 1),
    "fsr_balanced_fg": ("balanced", 1),
    "fsr_perf_fg": ("performance", 1),
    "fsr_ultra_fg": ("ultra", 1),
}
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
MODELS = {-1: "Jogo / NVIDIA App", 0: "Automático", 10: "J", 11: "K", 12: "L", 13: "M"}
DISTANCES = (None, 2, 3, 5, 10)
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


def defaults(profile: str) -> dict:
    if profile not in PRESETS:
        raise ValueError("Perfil DLSS desconhecido.")
    if profile in DLSS310_DEFAULTS:
        mode, model, frames = DLSS310_DEFAULTS[profile]
        return {"profile": profile, "mode": mode, "model": model, "frames": frames, "distance": None}
    if profile in FSR_DEFAULTS:
        mode, frames = FSR_DEFAULTS[profile]
        return {"profile": profile, "mode": mode, "model": -1, "frames": frames, "distance": None}
    return {"profile": profile,
            "mode": "game", "model": -1,
            "frames": {"pvp": 0, "balanced": 1, "pve": 3, "mass": 0, "high_mass": 5}[profile],
            "distance": {"mass": 2, "high_mass": 10}.get(profile)}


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
    if profile in FSR_DEFAULTS:
        system = [
            "r.FidelityFX.FSR.Enabled=1",
            f"r.FidelityFX.FI.Enabled={int(frames > 0)}",
            "r.FidelityFX.FI.AllowAsyncWorkloads=0",
            "r.NGX.DLSS.Enable=0",
            "r.Streamline.DLSSG.Enable=0",
            "r.XeSS.Enabled=0",
            "r.VSync=0",
            "r.DynamicRes.OperationMode=0",
            *FSR_STABILITY_SETTINGS,
        ]
        if mode != "game":
            system.append(f"r.FidelityFX.FSR.QualityMode={FSR_QUALITY_MODES[mode]}")
            system.append(f"r.ScreenPercentage={MODE_SCALES[mode]}")
        if distance is not None:
            system.append(f"r.ViewDistanceScale={distance}")
        return {"SystemSettings": system}
    system = list(MASS_SETTINGS) if profile == "mass" else []
    if profile == "high_mass":
        system.extend(HIGH_MASS_SETTINGS)
    system += ["r.NGX.Enable=1", "r.NGX.DLSS.Enable=1",
               f"r.Streamline.DLSSG.Enable={int(frames > 0)}",
               "r.FidelityFX.FI.Enabled=0", "r.FidelityFX.FSR.Enabled=0", "r.XeSS.Enabled=0",
               "t.Streamline.Reflex.Mode=1", "r.VSync=0", "r.DynamicRes.OperationMode=0"]
    if profile in DLSS310_RAY_RECON:
        system.append("r.NGX.DLSS.DenoiserMode=1")
    if model != -1:
        system.append(f"r.NGX.DLSS.Preset={model}")
    if mode != "game":
        system.append(f"r.ScreenPercentage={MODE_SCALES[mode]}")
    if frames:
        system.append(f"r.Streamline.DLSSG.FramesToGenerate={frames}")
    if distance is not None:
        system.append(f"r.ViewDistanceScale={distance}")
    result = {"SystemSettings": system}
    if profile in DLSS310_DEFAULTS:
        result["/Script/StreamlineRHI.StreamlineSettings"] = ["bAllowOTAUpdate=True"]
    if profile in ("mass", "high_mass"):
        result["/Script/Engine.Engine"] = ["bSmoothFrameRate=False", "bUseFixedFrameRate=False"]
    return result
