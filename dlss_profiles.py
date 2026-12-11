"""Perfis experimentais do documento fornecido; não instalam DLSS nem validam suporte no jogo."""

PRESETS = {
    "pvp": "PvP: Performance M, FG desligado",
    "balanced": "Equilíbrio: Balanced K, FG 2x",
    "pve": "PvE: Performance M, FG 4x",
    "mass": "Mass Combat: distância 5x, detalhes elevados, efeitos reduzidos (experimental)",
    "high_mass": "High Astral + Mass Combat: vegetação/sombras muito altas, DLSS L, FG até 6x",
}
MODE_LABELS = {
    "dlaa": "DLAA / nativo (100%)",
    "quality": "Quality (66,67%)",
    "balanced": "Balanced (58%)",
    "performance": "Performance (50%)",
    "ultra": "Ultra Performance (33,33%)",
}
MODE_SCALES = {"dlaa": "100", "quality": "66.6667", "balanced": "58",
               "performance": "50", "ultra": "33.3333"}
MODELS = {0: "Automático", 10: "J", 11: "K", 12: "L", 13: "M"}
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
MASS_SETTINGS = """r.ViewDistanceScale=5.0
r.SkeletalMeshLODBias=-2
r.SkeletalMeshLODRadiusScale=2.0
r.StaticMeshLODDistanceScale=0.5
r.LandscapeLODBias=0
r.LandscapeLODDistributionScale=2.0
r.LandscapeLOD0DistributionScale=2.0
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
r.TextureStreaming=1
r.Streaming.PoolSize=6144
r.Streaming.LimitPoolSizeToVRAM=1
r.Streaming.MaxTempMemoryAllowed=256
r.Streaming.MipBias=0
r.Streaming.Boost=1
r.Streaming.FullyLoadUsedTextures=0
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
r.EmitterSpawnRateScale=0.75
r.ParticleLightQuality=0
r.SeparateTranslucencyScreenPercentage=75
fx.Niagara.QualityLevel=2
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
    return {"profile": profile,
            "mode": "ultra" if profile == "high_mass" else "balanced" if profile == "balanced" else "performance",
            "model": 12 if profile == "high_mass" else 11 if profile == "balanced" else 13,
            "frames": {"pvp": 0, "balanced": 1, "pve": 3, "mass": 0, "high_mass": 5}[profile],
            "distance": 10 if profile == "high_mass" else 5 if profile == "mass" else None}


def lines(config: dict) -> dict[str, list[str]]:
    if not isinstance(config, dict):
        raise ValueError("Configuração DLSS inválida.")
    profile, mode = config.get("profile"), config.get("mode")
    model, frames, distance = config.get("model"), config.get("frames"), config.get("distance")
    if (not isinstance(profile, str) or profile not in PRESETS
            or not isinstance(mode, str) or mode not in MODE_SCALES
            or type(model) is not int or model not in MODELS
            or type(frames) is not int or not 0 <= frames <= 5
            or "distance" not in config
            or (distance is not None and (type(distance) is not int or distance not in DISTANCES))):
        raise ValueError("Configuração DLSS inválida: escolha um dos valores do menu 8.")
    system = list(MASS_SETTINGS) if profile == "mass" else []
    if profile == "high_mass":
        system.extend(HIGH_MASS_SETTINGS)
    system += ["r.NGX.Enable=1", "r.NGX.DLSS.Enable=1", f"r.NGX.DLSS.Preset={model}",
               f"r.ScreenPercentage={MODE_SCALES[mode]}",
               f"r.Streamline.DLSSG.Enable={int(frames > 0)}",
               "r.FidelityFX.FI.Enabled=0", "r.FidelityFX.FSR.Enabled=0", "r.XeSS.Enabled=0",
               "t.Streamline.Reflex.Mode=1", "r.VSync=0", "r.DynamicRes.OperationMode=0"]
    if frames:
        system.append(f"r.Streamline.DLSSG.FramesToGenerate={frames}")
    system = [line for line in system if not line.startswith("r.ViewDistanceScale=")]
    if distance is not None:
        system.append(f"r.ViewDistanceScale={distance}")
    result = {"SystemSettings": system}
    if profile in ("mass", "high_mass"):
        result["/Script/Engine.Engine"] = ["bSmoothFrameRate=False", "bUseFixedFrameRate=False"]
    return result
