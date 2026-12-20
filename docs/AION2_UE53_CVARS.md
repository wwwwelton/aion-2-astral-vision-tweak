# Catálogo de Arquivos `.ini` e CVars Extraídas do AION 2 (UE 5.3.0)

Referência técnica gerada automaticamente a partir dos **110 arquivos `.ini`** extraídos (somente leitura) de `pakchunk0-Windows.pak` do cliente **AION 2 Global (Steam)** e salvos localmente em `extracted_aion2_inis/` *(pasta ignorada pelo `.gitignore` para não versionar arquivos proprietários/chaves da NCSOFT no repositório público)*.

- **Total de arquivos `.ini` extraídos:** `110`
- **Total de CVars únicas catalogadas:** `490`

## Principais arquivos extraídos em `extracted_aion2_inis/`

| Arquivo | Finalidade |
|---|---|
| `Aion2/Config/DefaultScalability.ini` | Grupos `MassiveGameQuality@0..@Cine`, `EffectsQuality`, `ViewDistanceQuality` e `ShadowQuality` específicos do AION 2 |
| `Aion2/Config/DefaultEngine.ini` | Configuração central da engine (`PhysicsSettings`, `StreamingSettings`, `GarbageCollectionSettings`, `SystemSettings`, `ConsoleVariables`) |
| `Aion2/Config/ConsoleVariablesGame.ini` | CVars exclusivas de inicialização do AION 2 (`g.char.LightOnPlayer`, `g.DamageMotion.*`, `UMG.AsyncAnimationControlFlow`, `g.nameplate.rt.Enable`) |
| `Aion2/Config/DefaultDeviceProfiles.ini` | Perfis de dispositivo Windows/Mobile com CVars oficiais de redução extrema da NCSOFT (`g.OptimizeChar.Other.ControlRig*`, `wp.PlatformLOD`, `r.Shadow.CachedShadows*`) |
| `Aion2/Config/Windows/WindowsEngine.ini` | Overrides específicos do cliente Windows (áudio, shaders, `FluidFlux`) |
| `Engine/Config/BaseScalability.ini` | Tabela base da UE 5.3 (`@0`, `@1`, `@2`, `@3`, `@Cine`) para todos os grupos gráficos |
| `Engine/Config/BaseEngine.ini` | Defaults da Unreal Engine 5.3 (GC, Streaming, Renderer, Chaos, RHI) |

## Opções e Perfis do Astral Vision (referência cruzada)

| Código | Perfil / Opção | Foco principal |
|---|---|---|
| `0- PerfMod` | 4 tiers (`MaxPerf`, `Balanced Sharp`, `Ultra 8GB`, `Ultra BudgetFix`) | Fix PSO + streaming + cortes escalonados de GPU/CPU |
| `PT- Potato Mode` | `Potato Mode (Reddit)`, `Semi-Potato`, `Potato-Massive` | Cortes extremos de GPU (sombras/AO/efeitos OFF); `Potato-Massive` soma visão 10x + RAM segura |
| `W- Mass PvP Max Vision` | Bundle `Engine.ini` + `GameUserSettings.ini` + `Scalability.ini` | PvP massivo com visão 10x, players no máximo, `a.ParallelAnim*=1` e rigs/sombras/Lumen OFF |
| `1` a `5` | `Very Low`, `Default`, `Normal`, `High`, `Very High` | Perfis clássicos Astral Vision com variantes modulares (`TSR/TAA`, `Astral/Default Shadows`, `Clouds`, `Lumen`) |
| `6- Clear Visuals` | Limpeza de pós-processamento | Remove DoF, Motion Blur, CA e Film Grain mantendo visual original |
| `7- Ultra Realistic` | Bundle `@Cine` completo | Qualidade máxima `@Cine` UE 5.3 + AION 2 (AIS 1024 px, FluidFlux, HairStrands, Lumen Cinematic, TSR + FG 3x) |
| `[DL]` / `DLSS [F2]` | `Ultra Realistic DLSS (310.6)` e presets DLSS | DLSS 4.5 (`310.6.0.0`), Quality, Modelo `M` (`13`), Ray Recon (`DenoiserMode=1`), FG 3x e OTA |
| `[@C]` | `@Cine da UE 5.3` (`UE5.3 Cine.txt`) | Aplica `@Cine` da UE 5.3 sobre qualquer perfil sem trocar upscaler/DLSS |
| `[CPU]` | `CPU Extreme Mass Vision.txt` | Redução extrema de CPU (Xeon 2699 v3 / low-IPC) mantendo `ServerVisible=6000`, `MeshVisible=140`, `NormalNPC=-1`, `ViewDistanceScale=10.0` e `MaxSubsteps=2` |
| `A`, `L`, `G`, `F`, `S`, `H`, `J`, `K`, `O`, `T`, `X`, `Y`, `Z`, `M`, `N` | Extras em `Opções [F1]` | Iluminação, latência, FSR FI/estabilidade, PSO, cortes de Lumen/vegetação/sombras, distância 10x/baixa, experimentais e memória original |

---

## 1. AION 2 — Personagens, Multidões, Mass Combat e Pools (`g.*`) (69)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `g.Accessory.DefineDistanceCullData` | `"30:500, 10:300"`, `"30:600, 10:400"`, `"30:650, 10:450"`, `"30:700, 10:500"`, `"30:750, 10:550"`, `"30:800, 10:600"` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Distância de culling de acessórios cosméticos por contagem de personagens. |
| `g.ActContainer.FXVisiblePriority` | `1`, `2`, `3` | `DefaultScalability.ini` | Prioridade de exibição de efeitos de habilidades (1=essenciais, 3=todos). |
| `g.Asset.DisablePreload` | `1` | `BaseDeviceProfiles.ini` | Desativa pré-carregamento de assets na inicialização. |
| `g.Asset.TutorialPreloadFx` | `true` | `DefaultEngine.ini` | Pré-carrega efeitos de tutorial na memória. |
| `g.AssetLoadHelper.ForceSyncLoad` | `False` | `ConsoleVariablesEditor.ini` | Força carregamento síncrono de assets (False evita travadas). |
| `g.AutoArtMoveSpeed.Npc` | `true` | `ConsoleVariablesGame.ini` | Sincronização automática de velocidade de animação de movimento em NPCs. |
| `g.AutoArtMoveSpeed.Pc` | `true` | `ConsoleVariablesGame.ini` | Sincronização automática de velocidade de animação de movimento em jogadores. |
| `g.AutoArtMoveSpeed.Vehicle` | `true` | `ConsoleVariablesGame.ini` | Sincronização automática de velocidade de animação em montarias/veículos. |
| `g.Cutscene.EnableSkipForMobile` | `false` | `ConsoleVariablesGame.ini` | Permite pular cutscenes em perfis mobile. |
| `g.DamageMotion.AdditinalPhysicalHitEnable` | `false`, `true` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Ativa física adicional de reação ao receber dano (peso de CPU em PvP massivo). |
| `g.DamageMotion.BonePhysicalHitAlpha` | `0.7` | `ConsoleVariablesGame.ini` | Intensidade (alpha) da simulação física de ossos no impacto de dano. |
| `g.DamageMotion.BonePhysicalHitBlendOutTime` | `0.15` | `ConsoleVariablesGame.ini` | Tempo de saída do blend da física de ossos ao sofrer dano. |
| `g.DamageMotion.BonePhysicalHitEnable` | `0`, `1` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Ativa simulação física de ossos em impactos de dano (0 reduz CPU em multidões). |
| `g.DamageMotion.BonePhysicalHitImpulseMultiplier` | `15` | `ConsoleVariablesGame.ini` | Multiplicador de impulso físico aplicado aos ossos no impacto. |
| `g.DamageMotion.BonePhysicalHitTime` | `0.2` | `ConsoleVariablesGame.ini` | Duração do efeito físico de impacto nos ossos. |
| `g.DamageMotion.FullBody.BlendInTime` | `0` | `ConsoleVariablesGame.ini` | Tempo de entrada do blend de animação corporal de dano. |
| `g.ElectraPlayer.FixDecoding` | `false` | `ConsoleVariablesGame.ini` | Workaround de decodificação de vídeo no ElectraPlayer. |
| `g.ElectraPlayer.MetalTextureCacheAge` | `0.1` | `BaseDeviceProfiles.ini` | Tempo de retenção de cache de textura no ElectraPlayer (Metal/iOS). |
| `g.Glide.CannotGliding` | `0` | `ConsoleVariablesGame.ini` | Flag de bloqueio de voo/planagem (uso interno do cliente). |
| `g.GroundPathFind.LoopLimit` | `1024` | `ConsoleVariablesGame.ini` | Limite máximo de iterações do pathfinding terrestre. |
| `g.IncrementalTable.Enable` | `1` | `BaseDeviceProfiles.ini` | Habilita carregamento incremental de tabelas de dados do jogo. |
| `g.ObjectPool.CharacterPoolCleanupTime` | `30` | `BaseDeviceProfiles.ini` | Intervalo (s) de limpeza do pool de objetos de personagens. |
| `g.ObjectPool.CharacterPoolOptimizerPeriod` | `10` | `BaseDeviceProfiles.ini` | Período (s) de otimização do pool de personagens. |
| `g.ObjectPool.CharacterPoolVacancyPeriod` | `10` | `BaseDeviceProfiles.ini` | Período (s) de verificação de vagas ociosas no pool de personagens. |
| `g.ObjectPool.CharacterPoolVacancyResizeRatio` | `1.0` | `BaseDeviceProfiles.ini` | Fator de redimensionamento de vagas no pool de personagens. |
| `g.ObjectPool.MIDPoolMinVacancy` | `0` | `BaseDeviceProfiles.ini` | Mínimo de vagas mantidas no pool de Material Instance Dynamic. |
| `g.ObjectPool.MIDPoolVacancyPeriod` | `10` | `BaseDeviceProfiles.ini` | Período (s) de ajuste do pool de Material Instance Dynamic. |
| `g.ObjectPool.MIDPoolVacancyResizeRatio` | `1.0` | `BaseDeviceProfiles.ini` | Fator de redimensionamento do pool de Material Instance Dynamic. |
| `g.ObjectPool.PetPoolCleanupTime` | `30` | `BaseDeviceProfiles.ini` | Intervalo (s) de limpeza do pool de pets. |
| `g.ObjectPool.PetPoolOptimizerPeriod` | `10` | `BaseDeviceProfiles.ini` | Período (s) de otimização do pool de pets. |
| `g.ObjectPool.PetPoolVacancyPeriod` | `10` | `BaseDeviceProfiles.ini` | Período (s) de verificação de vagas no pool de pets. |
| `g.ObjectPool.PetPoolVacancyResizeRatio` | `1.0` | `BaseDeviceProfiles.ini` | Fator de redimensionamento do pool de pets. |
| `g.ObjectPool.SkeletalMeshPoolCleanupTime` | `30` | `BaseDeviceProfiles.ini` | Intervalo (s) de limpeza do pool de Skeletal Meshes. |
| `g.ObjectPool.SkeletalMeshPoolOptimizerPeriod` | `10` | `BaseDeviceProfiles.ini` | Período (s) de otimização do pool de Skeletal Meshes. |
| `g.ObjectPool.SkeletalMeshPoolVacancyPeriod` | `10` | `BaseDeviceProfiles.ini` | Período (s) de vagas ociosas no pool de Skeletal Meshes. |
| `g.ObjectPool.SkeletalMeshPoolVacancyResizeRatio` | `1.0` | `BaseDeviceProfiles.ini` | Fator de redimensionamento do pool de Skeletal Meshes. |
| `g.ObjectPool.VacancyOptimizer_CommonPeriod` | `10` | `BaseDeviceProfiles.ini` | Período comum (s) do otimizador de pools. |
| `g.ObjectPool.VacancyOptimizer_CommonResizeRatio` | `1.0` | `BaseDeviceProfiles.ini` | Fator comum de redimensionamento dos pools. |
| `g.OptimizeChar.Flux.Count` | `0`, `5` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Máximo de personagens interagindo com FluidFlux/água física (0 poupa CPU/GPU). |
| `g.OptimizeChar.Flux.Distance` | `0.0`, `2000.0`, `4000.0` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Distância máxima de interação FluidFlux por personagem. |
| `g.OptimizeChar.IK.Count` | `0`, `10`, `20`, `25`, `30` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Máximo de personagens com Inverse Kinematics ativo (0 poupa muita CPU). |
| `g.OptimizeChar.LightMovement.Count` | `-1`, `0`, `10`, `20`, `30` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Máximo de personagens com luzes móveis dinâmicas (-1=ilimitado, 0=desliga). |
| `g.OptimizeChar.LightMovement.Distance` | `0.0`, `2000.0`, `2500.0` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Distância máxima de luzes móveis por personagem. |
| `g.OptimizeChar.MeshCollision.Count` | `0`, `10`, `20`, `30` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Máximo de personagens com colisão de malha ativa (0 alivia Chaos/CPU). |
| `g.OptimizeChar.MeshCollision.Distance` | `0.0`, `1500.0`, `2000.0`, `2500.0` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Distância máxima para colisão de malha de personagens. |
| `g.OptimizeChar.MeshVisible.Count` | `100`, `120`, `140`, `60`, `80` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Quantidade máxima de malhas de jogadores visíveis (60 em @0 até 140 em @Cine). |
| `g.OptimizeChar.MeshVisible.NormalNPC.Count` | `-1` | `DefaultScalability.ini` | Limite de malhas de NPCs/mobs visíveis (-1 = sem limite). |
| `g.OptimizeChar.OptimizeCharSimpleShadow.DynamicDistance` | `0`, `1000`, `1500`, `2000` | `DefaultScalability.ini` | Distância de sombra dinâmica simplificada em personagens (0 desliga). |
| `g.OptimizeChar.OptimizeCharSimpleShadow.Type` | `1`, `2` | `DefaultScalability.ini` | Tipo de sombra simplificada de personagem (1=leve, 2=detalhada). |
| `g.OptimizeChar.Other.ControlRigBodyEnable` | `false` | `BaseDeviceProfiles.ini` | ControlRig corporal em outros jogadores (false corta grande gargalo de CPU). |
| `g.OptimizeChar.Other.ControlRigCapeEnable` | `false` | `BaseDeviceProfiles.ini` | ControlRig de capa em outros jogadores (false poupa CPU). |
| `g.OptimizeChar.Other.ControlRigPantsEnable` | `false` | `BaseDeviceProfiles.ini` | ControlRig de calças/tecido em outros jogadores (false poupa CPU). |
| `g.OptimizeChar.Other.ControlRigWeaponEnable` | `false` | `BaseDeviceProfiles.ini` | ControlRig de armas em outros jogadores (false poupa CPU). |
| `g.OptimizeChar.PetSpawn.Count` | `10`, `15`, `20`, `25`, `5` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Quantidade máxima de pets cosméticos spawnados em tela (0 poupa CPU). |
| `g.OptimizeChar.ServerVisible.Length` | `3000`, `3800`, `4500`, `5200`, `6000` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Raio máximo de visibilidade de personagens vindos do servidor (3000 a 6000). |
| `g.OptimizeChar.ServerVisible.MinLength` | `1500`, `2000`, `2500` | `DefaultScalability.ini` | Raio mínimo garantido de visibilidade de personagens (1500 a 2500). |
| `g.Ragdoll.Enable` | `false`, `true` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Habilita física ragdoll em corpos (false reduz custo de física na CPU). |
| `g.Skill.CancelEffect` | `true` | `ConsoleVariablesGame.ini` | Exibe efeito visual ao cancelar habilidades. |
| `g.Target.LockOnOffDistance` | `1000` | `ConsoleVariablesGame.ini` | Distância de travamento/destravamento de alvo. |
| `g.Teleport.EnableOtherMapTeleportPreload` | `True` | `DefaultEngine.ini` | Pré-carrega assets ao teleportar entre mapas diferentes. |
| `g.Teleport.EnableSameMapTeleportPreload` | `True` | `DefaultEngine.ini` | Pré-carrega assets ao teleportar no mesmo mapa. |
| `g.TimeoutForBlockOnRenderFence` | `3000000` | `BaseDeviceProfiles.ini` | Timeout (us) de espera na render fence. |
| `g.VisualWear.DefineDistanceCullData` | `"30:2500, 10:1000"`, `"30:3500, 10:1400"`, `"30:4000, 10:1600"`, `"30:4500, 10:1800"`, `"30:5000, 10:2000"` | `DefaultScalability.ini` | Distância de culling de visuais/trajes cosméticos. |
| `g.char.LightOnPlayer` | `true` | `ConsoleVariablesGame.ini` | Ativa luz dinâmica dedicada sobre personagens (false poupa CPU/GPU em multidões). |
| `g.createchar.class.cancreateall` | `0` | `ConsoleVariablesGame.ini` | Flag interna de criação de classes. |
| `g.login.np.default` | `false` | `ConsoleVariablesGame.ini` | Flag padrão de login NP. |
| `g.nameplate.rt.Enable` | `1` | `ConsoleVariablesGame.ini` | Render target de placas de nome (nameplates) dos personagens. |
| `g.option.DefaultGraphicDisplayRefreshRate` | `60` | `DefaultEngine.ini` | Taxa de atualização padrão exibida nas opções. |
| `g.test.DisableAllScreenMessages` | `0` | `ConsoleVariablesGame.ini` | Suprime mensagens de debug na tela. |

## 2. Animação e Orçamento de CPU (`a.*`) (8)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `a.Budget.DynamicBudgetRate` | `0.120`, `0.165`, `0.210`, `0.255`, `0.300` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Taxa de redução dinâmica do orçamento de animação (maior = mais agressivo p/ CPU). |
| `a.Budget.Enabled` | `1` | `DefaultEngine.ini` | Ativa o sistema de Animation Budget Allocator na UE 5.3. |
| `a.Budget.MaxDynamicBudgetInMs` | `15` | `DefaultEngine.ini` | Teto máximo de tempo (ms/frame) que animações podem consumir no GameThread (padrão 15 ms). |
| `a.Budget.MaxInterpolatedComponents` | `100`, `200`, `50` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Máximo de componentes de animação interpolados simultaneamente. |
| `a.Budget.MaxTickRate` | `10`, `15`, `20`, `25`, `30` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Intervalo/taxa máxima de redução de tick de animação em personagens distantes. |
| `a.Budget.MinDynamicBudgetInMs` | `3` | `DefaultEngine.ini` | Piso mínimo do orçamento dinâmico de animação (ms/frame). |
| `a.Budget.UseDynamicBudget` | `true` | `DefaultEngine.ini` | Permite ajuste dinâmico automático do orçamento de animação. |
| `a.RuntimeLeaderPose.Sig.TargetSignificanceLevel` | `5.0`, `6.0`, `7.0`, `8.0`, `9`, `9.0` | `DefaultScalability.ini`, `BaseDeviceProfiles.ini` | Nível de significância alvo para leader pose (maior = economiza mais CPU). |

## 3. Niagara e Efeitos (`fx.*` / `FX.*`) (11)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `FX.AllowGPUSorting` | `0` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Ordenação de partículas na GPU (0 desliga). |
| `fx.Budget.Enabled` | `true` | `DefaultEngine.ini` | Ativa limite de tempo de CPU/GPU para efeitos Niagara. |
| `fx.Budget.GameThread` | `3` | `DefaultEngine.ini` | Orçamento máximo (ms/frame) de Niagara no GameThread (padrão 3 ms). |
| `fx.Budget.GameThreadConcurrent` | `20` | `DefaultEngine.ini` | Orçamento concorrente (ms) de tarefas Niagara em worker threads (padrão 20). |
| `fx.Budget.RenderThread` | `3` | `DefaultEngine.ini` | Orçamento máximo (ms/frame) de Niagara no RenderThread (padrão 3 ms). |
| `fx.Niagara.ComponentWarnAsleepCullReaction` | `0` | `DefaultEngine.ini` | Suprime aviso quando componente Niagara adormece por culling. |
| `fx.Niagara.EnableBoxToPointDistance` | `true` | `DefaultEngine.ini` | Usa cálculo rápido box-to-point para distância de culling Niagara. |
| `fx.Niagara.MaxTubeSubdivisions` | `12`, `16`, `3`, `6`, `9` | `BaseScalability.ini` | Subdivisões máximas de ribbons/tubos Niagara (3 a 16). |
| `fx.Niagara.QualityLevel` | `0`, `1`, `2`, `3`, `4` | `DefaultScalability.ini`, `BaseScalability.ini` | Nível de qualidade global dos sistemas Niagara (0=mínimo, 4=@Cine). |
| `fx.NiagaraAllowGPUParticles` | `0` | `BaseDeviceProfiles.ini` | Permite partículas Niagara na GPU em perfis específicos. |
| `fx.NiagaraAllowRuntimeScalabilityChanges` | `1` | `WindowsEngine.ini` | Permite trocar qualidade Niagara em tempo real. |

## 4. World Partition e Streaming Assíncrono (`wp.*` / `s.*`) (25)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `s.AdaptiveAddToWorld.AddToWorldTimeSliceMax` | `5` | `DefaultEngine.ini` | Tempo máximo (ms/frame) adicionando níveis ao mundo (menor = menos engasgos na CPU). |
| `s.AdaptiveAddToWorld.AddToWorldTimeSliceMin` | `1` | `DefaultEngine.ini` | Tempo mínimo (ms/frame) adicionando níveis ao mundo. |
| `s.AdaptiveAddToWorld.Enabled` | `1` | `DefaultEngine.ini` | Ativa fatiamento adaptativo ao adicionar células de mundo. |
| `s.AdaptiveAddToWorld.TargetMaxTimeRemaining` | `0.1` | `DefaultEngine.ini` | Margem alvo de tempo restante no frame para streaming adaptativo. |
| `s.AdaptiveAddToWorld.TimeSliceMaxIncreasePerSecond` | `10` | `DefaultEngine.ini` | Velocidade máxima de aumento do time slice de streaming. |
| `s.AdaptiveAddToWorld.TimeSliceMaxReducePerSecond` | `10` | `DefaultEngine.ini` | Velocidade máxima de redução do time slice de streaming. |
| `s.AllowUnversionedContentInEditor` | `1` | `BaseDeviceProfiles.ini` | Parâmetro de streaming assíncrono / carregamento de níveis e pacotes na UE 5.3. |
| `s.AsyncLoadingThreadEnabled` | `True` | `DefaultEngine.ini`, `BaseEngine.ini` | Ativa thread dedicada de carregamento assíncrono de pacotes. |
| `s.EventDrivenLoaderEnabled` | `True` | `DefaultEngine.ini`, `BaseEngine.ini` | Ativa Event-Driven Loader (EDL) da Unreal para carga mais rápida. |
| `s.FlushStreamingOnExit` | `True` | `BaseEngine.ini` | Parâmetro de streaming assíncrono / carregamento de níveis e pacotes na UE 5.3. |
| `s.IoDispatcherBufferMemoryMB` | `2` | `BaseDeviceProfiles.ini` | Parâmetro de streaming assíncrono / carregamento de níveis e pacotes na UE 5.3. |
| `s.LevelStreamingActorsUpdateTimeLimit` | `5.0` | `BaseEngine.ini` | Limite (ms/frame) para atualizar atores recém-carregados (reduz stutters). |
| `s.LevelStreamingComponentsRegistrationGranularity` | `10` | `BaseEngine.ini` | Quantidade de componentes registrados por lote de frame. |
| `s.LevelStreamingComponentsUnregistrationGranularity` | `5` | `BaseEngine.ini` | Quantidade de componentes removidos por lote de frame. |
| `s.MaxPackageSummarySize` | `16384` | `BaseEngine.ini` | Parâmetro de streaming assíncrono / carregamento de níveis e pacotes na UE 5.3. |
| `s.MinBulkDataSizeForAsyncLoading` | `131072` | `BaseEngine.ini` | Parâmetro de streaming assíncrono / carregamento de níveis e pacotes na UE 5.3. |
| `s.PriorityAsyncLoadingExtraTime` | `15.0` | `BaseEngine.ini` | Parâmetro de streaming assíncrono / carregamento de níveis e pacotes na UE 5.3. |
| `s.PriorityLevelStreamingActorsUpdateExtraTime` | `5.0` | `BaseEngine.ini` | Parâmetro de streaming assíncrono / carregamento de níveis e pacotes na UE 5.3. |
| `s.TimeLimitExceededMinTime` | `0.005` | `BaseEngine.ini` | Parâmetro de streaming assíncrono / carregamento de níveis e pacotes na UE 5.3. |
| `s.TimeLimitExceededMultiplier` | `1.5` | `BaseEngine.ini` | Parâmetro de streaming assíncrono / carregamento de níveis e pacotes na UE 5.3. |
| `s.UnregisterComponentsTimeLimit` | `1.0` | `BaseEngine.ini` | Limite (ms/frame) para desregistrar componentes ao descarregar células. |
| `s.UseBackgroundLevelStreaming` | `True` | `DefaultEngine.ini`, `BaseEngine.ini` | Executa streaming de níveis em segundo plano. |
| `s.WarnIfTimeLimitExceeded` | `False` | `BaseEngine.ini` | Parâmetro de streaming assíncrono / carregamento de níveis e pacotes na UE 5.3. |
| `wp.PlatformLOD` | `2` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Nível de LOD de plataforma para World Partition. |
| `wp.Runtime.LoadingRangeRatio` | `0.75`, `0.85`, `1.0`, `1.25`, `1.5` | `BaseDeviceProfiles.ini`, `BaseScalability.ini` | Multiplicador do raio de carregamento de células do World Partition (0.75 a 1.5; afeta RAM). |

## 5. Garbage Collection (`gc.*`) (19)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `gc.ActorClusteringEnabled` | `False`, `True` | `DefaultEngine.ini`, `BaseEngine.ini` | Agrupa atores em clusters para acelerar varredura do Garbage Collector. |
| `gc.AllowParallelGC` | `True` | `BaseEngine.ini` | Executa Garbage Collection em paralelo em múltiplos núcleos. |
| `gc.AssetClustreringEnabled` | `False` | `BaseEngine.ini` | Parâmetro do Garbage Collector (gerenciamento de ciclo de vida de UObjects na RAM/CPU). |
| `gc.CreateGCClusters` | `True` | `BaseEngine.ini` | Habilita criação de clusters de objetos para GC mais rápido. |
| `gc.FlushStreamingOnGC` | `0` | `BaseEngine.ini` | Evita forçar flush completo de streaming durante o GC (0 = mais fluido). |
| `gc.IncrementalBeginDestroyEnabled` | `True` | `BaseEngine.ini` | Distribui destruição de objetos ao longo dos frames. |
| `gc.MaxObjectsInEditor` | `100000000`, `25165824` | `DefaultEngine.ini`, `BaseEngine.ini` | Parâmetro do Garbage Collector (gerenciamento de ciclo de vida de UObjects na RAM/CPU). |
| `gc.MaxObjectsInGame` | `2097152` | `DefaultEngine.ini` | Parâmetro do Garbage Collector (gerenciamento de ciclo de vida de UObjects na RAM/CPU). |
| `gc.MaxObjectsNotConsideredByGC` | `0`, `1` | `BaseDeviceProfiles.ini`, `BaseEngine.ini` | Parâmetro do Garbage Collector (gerenciamento de ciclo de vida de UObjects na RAM/CPU). |
| `gc.MinGCClusterSize` | `2`, `5` | `DefaultEngine.ini`, `BaseEngine.ini` | Parâmetro do Garbage Collector (gerenciamento de ciclo de vida de UObjects na RAM/CPU). |
| `gc.MultithreadedDestructionEnabled` | `True` | `BaseEngine.ini` | Habilita destruição de objetos em múltiplas threads. |
| `gc.NumRetriesBeforeForcingGC` | `10`, `5` | `DefaultEngine.ini`, `BaseEngine.ini` | Parâmetro do Garbage Collector (gerenciamento de ciclo de vida de UObjects na RAM/CPU). |
| `gc.PendingKillEnabled` | `True` | `BaseEngine.ini` | Parâmetro do Garbage Collector (gerenciamento de ciclo de vida de UObjects na RAM/CPU). |
| `gc.PreAllocateUObjectArray` | `False` | `DefaultEngine.ini` | Parâmetro do Garbage Collector (gerenciamento de ciclo de vida de UObjects na RAM/CPU). |
| `gc.SizeOfPermanentObjectPool` | `0`, `10485760` | `DefaultEngine.ini`, `BaseDeviceProfiles.ini`, `BaseEngine.ini` | Parâmetro do Garbage Collector (gerenciamento de ciclo de vida de UObjects na RAM/CPU). |
| `gc.TimeBetweenPurgingPendingKillObjects` | `61.1` | `BaseEngine.ini` | Intervalo (s) entre purgas do GC (padrão 61.1 s; valores altos retêm mais RAM). |
| `gc.UseDisregardForGCOnDedicatedServers` | `False` | `BaseEngine.ini` | Parâmetro do Garbage Collector (gerenciamento de ciclo de vida de UObjects na RAM/CPU). |
| `gc.VerifyGCObjectNames` | `False` | `DefaultEngine.ini` | Parâmetro do Garbage Collector (gerenciamento de ciclo de vida de UObjects na RAM/CPU). |
| `gc.VerifyUObjectsAreNotFGCObjects` | `False` | `BaseEngine.ini` | Parâmetro do Garbage Collector (gerenciamento de ciclo de vida de UObjects na RAM/CPU). |

## 6. Grupos de Escalabilidade (`sg.*`) (13)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `sg.AntiAliasingQuality` | `0`, `1`, `2`, `3`, `4` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Grupo de escalabilidade AntiAliasingQuality (0=Very Low, 1=Low, 2=Medium, 3=High, 4=@Cine). |
| `sg.CloudQuality` | `0`, `1`, `2`, `3`, `4` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Grupo de escalabilidade CloudQuality (0=Very Low, 1=Low, 2=Medium, 3=High, 4=@Cine). |
| `sg.EffectsQuality` | `0`, `1`, `2`, `3`, `4` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Grupo de escalabilidade EffectsQuality (0=Very Low, 1=Low, 2=Medium, 3=High, 4=@Cine). |
| `sg.FoliageQuality` | `0`, `1`, `2`, `3`, `4` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Grupo de escalabilidade FoliageQuality (0=Very Low, 1=Low, 2=Medium, 3=High, 4=@Cine). |
| `sg.GlobalIlluminationQuality` | `0`, `1`, `2`, `3`, `4` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Grupo de escalabilidade GlobalIlluminationQuality (0=Very Low, 1=Low, 2=Medium, 3=High, 4=@Cine). |
| `sg.MassiveGameQuality` | `0`, `1`, `2`, `3`, `4` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Grupo de escalabilidade MassiveGameQuality (0=Very Low, 1=Low, 2=Medium, 3=High, 4=@Cine). |
| `sg.ModelQuality` | `0`, `1`, `2`, `3`, `4` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Grupo de escalabilidade ModelQuality (0=Very Low, 1=Low, 2=Medium, 3=High, 4=@Cine). |
| `sg.PostProcessQuality` | `0`, `1`, `2`, `3`, `4` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Grupo de escalabilidade PostProcessQuality (0=Very Low, 1=Low, 2=Medium, 3=High, 4=@Cine). |
| `sg.ReflectionQuality` | `0`, `1`, `2`, `3`, `4` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Grupo de escalabilidade ReflectionQuality (0=Very Low, 1=Low, 2=Medium, 3=High, 4=@Cine). |
| `sg.ShadingQuality` | `0`, `1`, `2`, `3`, `4` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Grupo de escalabilidade ShadingQuality (0=Very Low, 1=Low, 2=Medium, 3=High, 4=@Cine). |
| `sg.ShadowQuality` | `0`, `1`, `2`, `3`, `4` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Grupo de escalabilidade ShadowQuality (0=Very Low, 1=Low, 2=Medium, 3=High, 4=@Cine). |
| `sg.TextureQuality` | `0`, `1`, `2`, `3`, `4` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Grupo de escalabilidade TextureQuality (0=Very Low, 1=Low, 2=Medium, 3=High, 4=@Cine). |
| `sg.ViewDistanceQuality` | `0`, `1`, `2`, `3`, `4` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Grupo de escalabilidade ViewDistanceQuality (0=Very Low, 1=Low, 2=Medium, 3=High, 4=@Cine). |

## 7. Vegetação e Grama (`foliage.*`) (8)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `foliage.CullDistanceScale` | `0.6`, `0.7`, `0.8`, `0.9`, `1.0` | `BaseScalability.ini` | Multiplicador da distância de desaparecimento de vegetação. |
| `foliage.DensityScale` | `1.0` | `BaseScalability.ini` | Multiplicador de densidade de vegetação. |
| `foliage.DistanceDensity` | `0`, `1` | `BaseScalability.ini` | Ativa redução progressiva de densidade de vegetação à distância. |
| `foliage.DistanceDensity.End` | `10000`, `20000`, `30000` | `BaseScalability.ini` | Distância final para densidade mínima de vegetação. |
| `foliage.DistanceDensity.Max` | `0.3`, `0.4`, `0.6`, `1.0` | `BaseScalability.ini` | Densidade máxima de vegetação de perto. |
| `foliage.DistanceDensity.Min` | `0.0`, `0.2`, `0.3`, `0.7` | `BaseScalability.ini` | Densidade mínima de vegetação à distância. |
| `foliage.DistanceDensity.Start` | `3000`, `5000` | `BaseScalability.ini` | Distância inicial para redução de densidade de vegetação. |
| `foliage.MinLOD` | `-1` | `BaseScalability.ini` | LOD mínimo permitido para vegetação (-1 = padrão do asset). |

## 8. Interface UI, Slate, UMG e FPS (`Slate.*` / `UMG.*` / `t.*`) (6)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `NCET.EnableMobileUITextScaling` | `1` | `DefaultEngine.ini` | Escala de texto UI do módulo NCET. |
| `Slate.EnableGlobalInvalidation` | `1` | `DefaultEngine.ini` | Evita redesenhar toda a interface UI a cada frame (grande ganho de CPU). |
| `Slate.RequireFocusForGamepadInput` | `True` | `ConsoleVariablesGame.ini` | Exige foco da janela para entrada de controle. |
| `Slate.Transform.FullscreenMouseInput` | `False` | `ConsoleVariablesEditor.ini`, `ConsoleVariablesEmulator.ini`, `ConsoleVariablesGame.ini` | Transformação de coordenadas do mouse em tela cheia. |
| `UMG.AsyncAnimationControlFlow` | `True` | `ConsoleVariablesEditor.ini`, `ConsoleVariablesEmulator.ini`, `ConsoleVariablesGame.ini` | Executa fluxo de controle de animações UMG de forma assíncrona. |
| `t.maxFPS` | `0` | `ConsoleVariablesEditor.ini` | Limite de quadros por segundo (0 = ilimitado). |

## 9. Renderização UE 5.3 — Lumen, GI e AO (`r.Lumen*` / `r.*AO*`) (44)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `r.AOQuality` | `1`, `2` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.AmbientOcclusion.QualityLevel` | `0`, `1`, `2`, `3`, `4` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.DistanceFieldAO` | `1` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.DistanceFieldShadowing` | `0` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.DistanceFields` | `0`, `1` | `BaseDeviceProfiles.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.DistanceFields.BrickAtlasDepthGrowSizeZ` | `2`, `4` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.Lumen.DiffuseIndirect.Allow` | `0`, `1` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.FinalGather.DownsampledFactor` | `1`, `2` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.Reflections.Allow` | `0`, `1` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.Reflections.DistantScreenTraces` | `0` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.Reflections.DownsampleFactor` | `2` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.Reflections.MaxRoughnessToTrace` | `0.1`, `0.2`, `0.3` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.Reflections.MaxRoughnessToTraceForFoliage` | `0.1`, `0.2`, `0.3` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.Reflections.RadianceCache` | `1` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.Reflections.ScreenSpaceReconstruction.TonemapMode` | `1`, `2` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.Reflections.TraceMeshSDFs` | `0` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.ScreenProbeGather.BackedOnlyByWorldProbes` | `0`, `1` | `DefaultEngine.ini`, `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.ScreenProbeGather.DownsampleFactor` | `16`, `24`, `32`, `48` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.ScreenProbeGather.FullResolutionJitterWidth` | `1` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.ScreenProbeGather.IrradianceFormat` | `0`, `1` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.ScreenProbeGather.RadianceCache` | `1` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.ScreenProbeGather.RadianceCache.GridResolution` | `16`, `32`, `48` | `DefaultEngine.ini`, `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.ScreenProbeGather.RadianceCache.NumProbesToTraceBudget` | `200`, `300` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.ScreenProbeGather.RadianceCache.ProbeResolution` | `16`, `32`, `8` | `DefaultEngine.ini`, `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.ScreenProbeGather.ScreenTraces.HZBTraversal.FullResDepth` | `0`, `1` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.ScreenProbeGather.ShortRangeAO` | `0`, `1` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.ScreenProbeGather.SpatialFilterNumPasses` | `0`, `1`, `2`, `3` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.ScreenProbeGather.StochasticInterpolation` | `1` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.ScreenProbeGather.TracingOctahedronResolution` | `8` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.TraceGlobalSDFs.Allow` | `1` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.TraceMeshSDFs` | `1` | `DefaultEngine.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.TraceMeshSDFs.Allow` | `0`, `1` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.TranslucencyReflections.FrontLayer.Enable` | `0` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.Lumen.TranslucencyVolume.Enable` | `0` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.LumenScene.Radiosity.HemisphereProbeResolution` | `2`, `4` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.LumenScene.Radiosity.ProbeSpacing` | `10`, `6` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.LumenScene.Radiosity.UpdateFactor` | `128`, `64`, `96` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.LumenScene.SurfaceCache.AtlasSize` | `1024`, `2048`, `4096`, `512` | `DefaultEngine.ini`, `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.LumenScene.SurfaceCache.CardMaxResolution` | `128`, `512`, `64` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.LumenScene.SurfaceCache.NumFramesToKeepUnusedPages` | `256`, `32`, `64` | `BaseScalability.ini` | Parâmetro do sistema de iluminação global e reflexos Lumen (UE 5.3). |
| `r.ResolveAO.UseHZB` | `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SSAO.TemporalFilter` | `1` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.SkyAtmosphere.LUT32` | `1` | `BaseDeviceProfiles.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |
| `r.SkyLight.RealTimeReflectionCapture` | `0`, `1` | `BaseScalability.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |

## 10. Renderização UE 5.3 — Sombras, VSM e Luzes (`r.Shadow*` / `r.Light*`) (37)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `r.AllowLocalLightsCastShadows` | `0`, `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.CapsuleShadows` | `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.ContactShadows` | `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.LightFunctionQuality` | `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.LightMaxDrawDistanceScale` | `0.3`, `0.5`, `0.7`, `0.9`, `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.LightShaftQuality` | `0`, `1` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.Shadow.CSM.MaxCascades` | `2`, `3`, `4` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini`, `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.CSM.TransitionScale` | `1`, `1.0` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.CSMShadowDistanceFadeoutMultiplier` | `2.5` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.CachedShadowsCastFromMovablePrimitives` | `0` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.DetectVertexShaderLayerAtRuntime` | `1` | `WindowsEngine.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.DistanceScale` | `0.75`, `1` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.Hybrid.ExcludeWPO` | `0`, `1` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.MaxCSMResolution` | `1024`, `2048`, `4096`, `512` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini`, `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.MaxNumPointShadowCacheUpdatesPerFrame` | `1` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.MaxNumSpotShadowCacheUpdatesPerFrame` | `1` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.MaxResolution` | `1024`, `2048`, `4096`, `512` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini`, `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.NaniteLODBias` | `-0.5`, `0`, `0.25`, `0.5`, `0.75` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.PerObject` | `0`, `1` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.PerObject.TexelsPerPixel` | `1.0`, `2.0`, `3.0`, `3.5` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.PreShadowResolutionFactor` | `0.5`, `1.0` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.RadiusThreshold` | `0`, `0.01`, `0.02`, `0.03`, `0.04` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.Virtual.Enable` | `1` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.Virtual.Enable.BackingShadow.Forward` | `1` | `DefaultEngine.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.Virtual.Hybrid.Clipmap.LogBase` | `2.0`, `4.0`, `6.0` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.Virtual.MaxPhysicalPages` | `2048`, `4096` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.Virtual.PhysicalFrameSizeInLog2` | `6`, `7` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.Virtual.ResolutionLodBiasDirectional` | `-0.5`, `-1.0` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.Virtual.ResolutionLodBiasDirectionalMoving` | `-0.5`, `-1.0` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.Virtual.ResolutionLodBiasLocal` | `1`, `2`, `3` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.Virtual.ResolutionLodBiasLocalMoving` | `2`, `3`, `4` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.Virtual.SMRT.RayCountDirectional` | `10`, `2`, `4`, `6`, `8` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.Virtual.SMRT.RayCountLocal` | `2`, `3`, `4` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.Virtual.SMRT.SamplesPerRayDirectional` | `2`, `4`, `6` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.Virtual.SMRT.SamplesPerRayLocal` | `1`, `2` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.Shadow.WholeSceneShadowCacheMb` | `40` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |
| `r.ShadowQuality` | `3`, `4`, `5` | `BaseScalability.ini` | Parâmetro de sombras (CSM / Virtual Shadow Maps / SMRT / cache). |

## 11. Renderização UE 5.3 — Nanite, LOD e Distância (`r.Nanite*` / `r.*Mesh*`) (12)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `r.DetailMode` | `0`, `1`, `2`, `3` | `BaseScalability.ini` | Parâmetro de distância de desenho, LOD de malhas e culling de geometria. |
| `r.InstanceCulling.MinScreenPercent` | `0` | `BaseScalability.ini` | Parâmetro de distância de desenho, LOD de malhas e culling de geometria. |
| `r.Nanite.MaxCandidateClusters` | `1048576`, `2097152`, `4194304`, `6291456`, `8388608` | `BaseScalability.ini` | Parâmetro de geometria virtualizada Nanite (UE 5.3). |
| `r.Nanite.MaxPixelsPerEdge` | `1`, `2`, `3`, `4`, `5` | `BaseScalability.ini` | Parâmetro de geometria virtualizada Nanite (UE 5.3). |
| `r.Nanite.Shadow.DisableProgrammableRaster` | `0` | `BaseScalability.ini` | Parâmetro de geometria virtualizada Nanite (UE 5.3). |
| `r.SkeletalMesh.DropLODDuringSerialize` | `-1` | `DefaultEngine.ini` | Parâmetro de distância de desenho, LOD de malhas e culling de geometria. |
| `r.SkeletalMesh.DynamicDataPoolBudget` | `24576` | `WindowsEngine.ini` | Parâmetro de distância de desenho, LOD de malhas e culling de geometria. |
| `r.SkeletalMesh.MinLodQualityLevel` | `3` | `BaseScalability.ini` | Parâmetro de distância de desenho, LOD de malhas e culling de geometria. |
| `r.SkeletalMeshHighQualityOptionalLOD` | `-1` | `DefaultEngine.ini` | Parâmetro de distância de desenho, LOD de malhas e culling de geometria. |
| `r.SkeletalMeshLODBias` | `0` | `BaseScalability.ini` | Parâmetro de distância de desenho, LOD de malhas e culling de geometria. |
| `r.SkeletalMeshLODRadiusScale` | `0.5`, `0.65`, `0.75`, `0.85`, `1` | `BaseScalability.ini` | Parâmetro de distância de desenho, LOD de malhas e culling de geometria. |
| `r.StaticMesh.MinLodQualityLevel` | `3` | `BaseScalability.ini` | Parâmetro de distância de desenho, LOD de malhas e culling de geometria. |

## 12. Renderização UE 5.3 — Texturas e Streaming VRAM (`r.Streaming*` / `r.VT*`) (20)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `r.MaxAnisotropy` | `0`, `2`, `4`, `8` | `BaseScalability.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.MipMapLODBias` | `0` | `BaseScalability.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.Streaming.AllowCloseTextureLooksLowRes` | `false`, `true` | `BaseScalability.ini`, `WindowsEngine.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.Streaming.AllowHLODTextureLooksLowRes` | `false`, `true` | `BaseScalability.ini`, `WindowsEngine.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.Streaming.AmortizeCPUToGPUCopy` | `0`, `1` | `BaseScalability.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.Streaming.Boost` | `0.5`, `1` | `BaseScalability.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.Streaming.DropNonRenderedTerrainTexture` | `false` | `WindowsEngine.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.Streaming.MaxNumTexturesToStreamPerFrame` | `0`, `1` | `BaseScalability.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.Streaming.MipBias` | `0`, `1`, `2` | `BaseScalability.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.Streaming.PoolSize` | `-1` | `BaseScalability.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.Streaming.PoolSize.AdjustBasedOnAvailableMem.MaxPoolSizeMB` | `2048` | `WindowsEngine.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.Streaming.PoolSize.AdjustBasedOnAvailableMem.MinPoolSizeMB` | `1024`, `128`, `256`, `512` | `BaseScalability.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.Streaming.PoolSize.AdjustBasedOnAvailableMem.Percentage` | `0.4`, `0.5`, `0.6`, `0.7`, `0.8` | `BaseScalability.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.Streaming.PoolSizeForMeshes` | `0` | `BaseScalability.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.Streaming.RenderAssetsArrayReservedSize` | `5000` | `BaseDeviceProfiles.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.Streaming.UseMobileLODBiasOnDesktopES31` | `0` | `DefaultEngine.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.VT.AnisotropicFiltering` | `True` | `DefaultEngine.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.VT.EnableAutoImport` | `False` | `DefaultEngine.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.VT.MaxAnisotropy` | `0`, `2`, `4`, `8` | `BaseScalability.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |
| `r.VT.PoolSizeScale` | `0`, `0.75`, `1`, `1.5`, `2` | `BaseScalability.ini` | Parâmetro de streaming de texturas, Virtual Texturing e filtragem anisotrópica. |

## 13. Renderização UE 5.3 & AION 2 — Nuvens, Neblina e Água (`r.Volumetric*` / `r.AIS.*` / `r.FluidFlux.*`) (25)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `r.AIS.ChangeFieldSize` | `2000`, `4000`, `8000` | `DefaultScalability.ini` | Parâmetro de simulação interativa de água/folhagem (AIS / FluidFlux / SingleLayerWater) do AION 2. |
| `r.AIS.ChangeUpdateFrames` | `30`, `45`, `60` | `DefaultScalability.ini` | Parâmetro de simulação interativa de água/folhagem (AIS / FluidFlux / SingleLayerWater) do AION 2. |
| `r.AIS.Foliage.RTSize` | `1024`, `256`, `512` | `DefaultScalability.ini` | Parâmetro de simulação interativa de água/folhagem (AIS / FluidFlux / SingleLayerWater) do AION 2. |
| `r.AIS.Foliage.Toggle` | `false`, `true` | `DefaultScalability.ini` | Parâmetro de simulação interativa de água/folhagem (AIS / FluidFlux / SingleLayerWater) do AION 2. |
| `r.AIS.SimpleWater.RTSize` | `1024`, `256`, `512` | `DefaultScalability.ini` | Parâmetro de simulação interativa de água/folhagem (AIS / FluidFlux / SingleLayerWater) do AION 2. |
| `r.AIS.SimpleWater.Toggle` | `false`, `true` | `DefaultScalability.ini` | Parâmetro de simulação interativa de água/folhagem (AIS / FluidFlux / SingleLayerWater) do AION 2. |
| `r.AIS.Water.RTSize` | `1024`, `512` | `DefaultScalability.ini` | Parâmetro de simulação interativa de água/folhagem (AIS / FluidFlux / SingleLayerWater) do AION 2. |
| `r.AIS.Water.Toggle` | `false`, `true` | `DefaultScalability.ini` | Parâmetro de simulação interativa de água/folhagem (AIS / FluidFlux / SingleLayerWater) do AION 2. |
| `r.FluidFlux.FarMeshFollowCameraInWrapMovedOutTiles` | `false`, `true` | `DefaultEngine.ini`, `WindowsEngine.ini` | Parâmetro de simulação interativa de água/folhagem (AIS / FluidFlux / SingleLayerWater) do AION 2. |
| `r.FluidFlux.UseWetCausticsDecal` | `0`, `1` | `DefaultScalability.ini` | Parâmetro de simulação interativa de água/folhagem (AIS / FluidFlux / SingleLayerWater) do AION 2. |
| `r.FluidFlux.WaveUpdateFramerate` | `15`, `20`, `30`, `45`, `60` | `DefaultScalability.ini` | Parâmetro de simulação interativa de água/folhagem (AIS / FluidFlux / SingleLayerWater) do AION 2. |
| `r.LocalHeightFog` | `0`, `1` | `BaseScalability.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |
| `r.VolumetricCloud` | `0`, `1` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini`, `BaseScalability.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |
| `r.VolumetricCloud.DistanceToSampleMaxCount` | `10`, `7` | `DefaultEngine.ini`, `BaseScalability.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |
| `r.VolumetricCloud.LOD.DistanceToSampleMaxCount` | `1.4`, `1.5` | `BaseScalability.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |
| `r.VolumetricCloud.LOD.ShadowViewRaySampleMaxCount` | `0.5`, `0.7` | `BaseScalability.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |
| `r.VolumetricCloud.LOD.ViewRaySampleMaxCount` | `0.7`, `0.8` | `BaseScalability.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |
| `r.VolumetricCloud.Shadow.ViewRaySampleMaxCount` | `10`, `20` | `BaseScalability.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |
| `r.VolumetricCloud.ShadowMap.NumCascades` | `1`, `2`, `3` | `BaseScalability.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |
| `r.VolumetricCloud.ViewRaySampleMaxCount` | `288`, `320`, `384` | `BaseScalability.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |
| `r.VolumetricFog.GridPixelSize` | `16`, `8` | `BaseScalability.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |
| `r.VolumetricFog.GridSizeZ` | `128`, `64`, `96` | `BaseScalability.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |
| `r.VolumetricFog.HistoryMissSupersampleCount` | `4` | `BaseScalability.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |
| `r.VolumetricRenderTarget.Mode` | `0`, `1` | `BaseScalability.ini` | Parâmetro de atmosfera, nuvens volumétricas, neblina e céu. |
| `r.Water.SingleLayer.Reflection` | `2 ; SkyLight`, `3 ; SSR` | `BaseScalability.ini` | Parâmetro de simulação interativa de água/folhagem (AIS / FluidFlux / SingleLayerWater) do AION 2. |

## 14. Renderização UE 5.3 — HairStrands, SSS e Materiais (`r.HairStrands*` / `r.SSS*`) (22)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `r.AnisotropicMaterials` | `0`, `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.HairStrands.ClustSize` | `64` | `DefaultEngine.ini` | Parâmetro de renderização/simulação de cabelo HairStrands (alto custo de CPU/GPU). |
| `r.HairStrands.Cluster.CullingLod.Distance` | `400` | `DefaultEngine.ini` | Parâmetro de renderização/simulação de cabelo HairStrands (alto custo de CPU/GPU). |
| `r.HairStrands.Components.FakeDeepShadow` | `1` | `DefaultEngine.ini` | Parâmetro de renderização/simulação de cabelo HairStrands (alto custo de CPU/GPU). |
| `r.HairStrands.DeepShadow` | `0` | `DefaultEngine.ini` | Parâmetro de renderização/simulação de cabelo HairStrands (alto custo de CPU/GPU). |
| `r.HairStrands.FakeDeepShadow.Distance` | `600` | `DefaultEngine.ini` | Parâmetro de renderização/simulação de cabelo HairStrands (alto custo de CPU/GPU). |
| `r.HairStrands.SkyAO.OnlyPC` | `1` | `DefaultEngine.ini` | Parâmetro de renderização/simulação de cabelo HairStrands (alto custo de CPU/GPU). |
| `r.HairStrands.SkyLighting.IntegrationType` | `1` | `ConsoleVariablesGame.ini` | Parâmetro de renderização/simulação de cabelo HairStrands (alto custo de CPU/GPU). |
| `r.HairStrands.VisibilityPPLL` | `1` | `DefaultEngine.ini` | Parâmetro de renderização/simulação de cabelo HairStrands (alto custo de CPU/GPU). |
| `r.HairStrands.Voxelization.Virtual.VoxelWorldSize` | `0.5` | `DefaultEngine.ini` | Parâmetro de renderização/simulação de cabelo HairStrands (alto custo de CPU/GPU). |
| `r.MaterialQualityLevel` | `0`, `1`, `2`, `3`, `4` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Refraction.OffsetQuality` | `0`, `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.RefractionQuality` | `0`, `2` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SSS.Burley.BilateralFilterKernelFunctionType` | `0`, `1` | `BaseScalability.ini` | Parâmetro de Subsurface Scattering (pele e materiais translúcidos). |
| `r.SSS.Burley.Quality` | `0`, `1` | `BaseScalability.ini` | Parâmetro de Subsurface Scattering (pele e materiais translúcidos). |
| `r.SSS.HalfRes` | `0` | `BaseScalability.ini` | Parâmetro de Subsurface Scattering (pele e materiais translúcidos). |
| `r.SSS.Quality` | `0`, `1` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini`, `BaseScalability.ini` | Parâmetro de Subsurface Scattering (pele e materiais translúcidos). |
| `r.SSS.SampleSet` | `1`, `2` | `BaseScalability.ini` | Parâmetro de Subsurface Scattering (pele e materiais translúcidos). |
| `r.SSS.Scale` | `0`, `1` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini`, `BaseScalability.ini` | Parâmetro de Subsurface Scattering (pele e materiais translúcidos). |
| `r.SubsurfaceUseTransmission` | `0`, `1` | `BaseScalability.ini` | Parâmetro de Subsurface Scattering (pele e materiais translúcidos). |
| `r.TranslucencyLightingVolumeDim` | `16`, `24`, `32`, `48`, `64` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.TranslucencyVolumeBlur` | `0`, `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |

## 15. Renderização UE 5.3 — AA, TSR e Pós-Processamento (`r.TSR*` / `r.Bloom*` / `r.SSR*`) (29)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `r.BloomQuality` | `0`, `2`, `3`, `4`, `5` | `ConsoleVariablesEmulator.ini`, `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` (+1) | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.DepthOfFieldQuality` | `1` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.EyeAdaptationQuality` | `2` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.FXAA.Quality` | `0`, `1`, `2`, `3`, `4` | `BaseScalability.ini` | Parâmetro de anti-aliasing (TSR/TAA/FXAA), upscaling ou pós-processamento. |
| `r.FastBlurThreshold` | `0`, `100`, `2`, `7` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.FidelityFX.CAS` | `0`, `1` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.FidelityFX.FI.UIMode` | `1` | `DefaultEngine.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.FidelityFX.FSR3.UseNativeDX12` | `False` | `DefaultEngine.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.FidelityFX.FSR3.UseRHI` | `True` | `DefaultEngine.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.Filter.SizeScale` | `0.6`, `0.7`, `0.8`, `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.LensFlareQuality` | `0`, `1`, `2` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.MotionBlurQuality` | `0` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.SSFMS` | `0`, `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SSMB.Quality` | `3`, `4` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.SSMB.Support` | `0`, `1` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.SSR.HalfResSceneColor` | `0`, `1` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.SSR.Quality` | `0`, `1`, `2`, `3` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini`, `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.SceneColorFormat` | `3`, `4` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SceneColorFringeQuality` | `0`, `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.TSR.History.R11G11B10` | `1` | `BaseScalability.ini` | Parâmetro de anti-aliasing (TSR/TAA/FXAA), upscaling ou pós-processamento. |
| `r.TSR.History.ScreenPercentage` | `100` | `BaseScalability.ini` | Parâmetro de anti-aliasing (TSR/TAA/FXAA), upscaling ou pós-processamento. |
| `r.TSR.History.UpdateQuality` | `0`, `1` | `BaseScalability.ini` | Parâmetro de anti-aliasing (TSR/TAA/FXAA), upscaling ou pós-processamento. |
| `r.TSR.RejectionAntiAliasingQuality` | `0`, `1`, `2` | `BaseScalability.ini` | Parâmetro de anti-aliasing (TSR/TAA/FXAA), upscaling ou pós-processamento. |
| `r.TSR.ShadingRejection.Flickering` | `0`, `1` | `BaseScalability.ini` | Parâmetro de anti-aliasing (TSR/TAA/FXAA), upscaling ou pós-processamento. |
| `r.TSR.ShadingRejection.TileOverscan` | `2` | `BaseScalability.ini` | Parâmetro de anti-aliasing (TSR/TAA/FXAA), upscaling ou pós-processamento. |
| `r.TSR.Velocity.Extrapolation` | `0`, `1` | `BaseScalability.ini` | Parâmetro de anti-aliasing (TSR/TAA/FXAA), upscaling ou pós-processamento. |
| `r.TemporalAA.Quality` | `0`, `1`, `2` | `BaseScalability.ini` | Parâmetro de anti-aliasing (TSR/TAA/FXAA), upscaling ou pós-processamento. |
| `r.Tonemapper.Quality` | `2`, `5` | `BaseScalability.ini` | Parâmetro de pós-processamento, AO, SSR ou filtros de imagem. |
| `r.Upscale.Quality` | `1`, `2`, `3` | `BaseScalability.ini` | Parâmetro de anti-aliasing (TSR/TAA/FXAA), upscaling ou pós-processamento. |

## 16. Renderização UE 5.3 — Shaders, PSO e D3D12 (`r.D3D12*` / `r.Shader*`) (17)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `r.D3D12.Depth24Bit` | `1` | `BaseDeviceProfiles.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.D3D12.UseAsyncTextureStreamOut` | `1` | `DefaultEngine.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.D3D12.UseCommittedTexturesNV` | `0` | `DefaultEngine.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.ShaderPipelineCache.Enabled` | `1` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.ShaderPipelineCache.LogPSO` | `1` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.ShaderPipelineCache.ReportPSO` | `1` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.Shaders.AllowUniqueSymbols` | `0` | `BaseEngine.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.Shaders.BoundsChecking` | `1` | `BaseDeviceProfiles.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.Shaders.GenerateSymbols` | `0` | `BaseEngine.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.Shaders.RemoveUnusedInterpolators` | `1` | `WindowsEngine.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.Shaders.SymbolPathOverride` | `""` | `BaseEngine.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.Shaders.Symbols` | `0` | `BaseEngine.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.Shaders.WriteSymbols` | `0` | `BaseEngine.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.Shaders.WriteSymbols.Zip` | `0` | `BaseEngine.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.Shaders.ZeroInitialise` | `1` | `BaseDeviceProfiles.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |
| `r.UseShaderBinaryCache` | `1` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.XGEShaderCompile` | `1` | `DefaultEngine.ini` | Parâmetro de compilação de shaders, cache PSO e RHI DirectX 12. |

## 17. Renderização UE 5.3 — Outras CVars (`r.*`) (125)

| CVar | Valores no cliente | Arquivos principais | Descrição |
|---|---|---|---|
| `r.AllowCapsuleLights` | `0`, `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.AllowFreezeRenderResourcePoolCleanup` | `true` | `WindowsEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.AllowGlobalClipPlane` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.AllowRectLights` | `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.AllowStaticLighting` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Android.DisableEarlyFragmentTests` | `1` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Android.DisableVulkanSM5Support` | `0`, `1` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Android.DisableVulkanSupport` | `0`, `1` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Android.GLESFlipYMethod` | `2` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Android.MaliMidgardIndexingBug` | `1` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.CookOutUnusedDetailModeComponents` | `1` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.CustomDepth` | `3` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.CustomDepthTemporalAAJitter` | `True` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.CustomFoldedSafeZoneRatio` | `0.9` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.CustomSafeZoneRatio` | `0.91`, `0.95` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.CustomUnsafeZones` | `"(L:fixed[0,0][0,30]);(L:fixed[0,-30][0,30])"`, `"(L:fixed[0,0][47,-0];L:fixed[-47,0][47,-0])"`, `"(L:fixed[0,0][50,0];L:fixed[-50,0][50,0])"`, `"(L:fixed[0,0][59,-0];L:fixed[-59,0][59,-0])"`, `"(L:free[0,-15][812,15]);(P:fixed[83,0][206,30])"`, `"(L:free[0,-15][844,15]);(P:fixed[92,0][206,30])"` … | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.D3D11.Depth24Bit` | `1` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DBuffer` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DOF.Gather.AccumulatorQuality` | `0        ; lower gathering accumulator quality`, `1        ; higher gathering accumulator quality` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DOF.Gather.EnableBokehSettings` | `0       ; no bokeh simulation when gathering`, `1       ; bokeh simulation when gathering` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DOF.Gather.PostfilterMethod` | `1          ; Median3x3 postfilering method`, `2          ; Max3x3 postfilering method` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DOF.Gather.ResolutionDivisor` | `2         ; do the gathering at full resolution`, `2         ; lower gathering resolution` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DOF.Gather.RingCount` | `3                 ; low number of samples when gathering`, `3                 ; medium number of samples when gathering`, `4                 ; medium number of samples when gathering`, `5                 ; high number of samples when gathering` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DOF.Kernel.MaxBackgroundRadius` | `0.006   ; required because low gathering and no scattering and not looking great at 1080p`, `0.012   ; required because of AccumulatorQuality=0`, `0.025` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DOF.Kernel.MaxForegroundRadius` | `0.006   ; required because low gathering and no scattering and not looking great at 1080p`, `0.012   ; required because of AccumulatorQuality=0`, `0.025` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DOF.Recombine.EnableBokehSettings` | `0    ; no bokeh simulation on slight out of focus`, `1    ; bokeh simulation on slight out of focus` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DOF.Recombine.Quality` | `0                ; no slight out of focus`, `1                ; cheap slight out of focus`, `2                ; highest slight out of focus` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DOF.Scatter.BackgroundCompositing` | `0    ; no foreground scattering`, `1    ; no background occlusion`, `2    ; additive background scattering`, `2    ; background scattering occlusion` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DOF.Scatter.EnableBokehSettings` | `0      ; no bokeh simulation when scattering`, `1      ; bokeh simulation when scattering`, `1      ; no bokeh simulation when scattering` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DOF.Scatter.ForegroundCompositing` | `0    ; no foreground scattering`, `1    ; additive foreground scattering` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DOF.Scatter.MaxSpriteRatio` | `0.04        ; only a maximum of 4% of scattered bokeh`, `0.1         ; only a maximum of 10% of scattered bokeh`, `0.25        ; only a maximum of 10% of scattered bokeh` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DOF.TemporalAAQuality` | `0                ; faster temporal accumulation`, `1                ; more stable temporal accumulation` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Decal.OpacityBorderMask` | `0.0025` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Decal.StencilSizeThreshold` | `-1`, `0.1` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DefaultBackBufferPixelFormat` | `0` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DefaultFeature.AmbientOcclusionStaticFraction` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DefaultFeature.AutoExposure` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DefaultFeature.MotionBlur` | `0` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DisableEngineAndAppRegistration` | `1` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DisableMaxDrawDistanceAndFadeRangeOfLocalLight` | `0`, `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.DynamicGlobalIlluminationMethod` | `1` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.EarlyZPass` | `0`, `3` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.ForceDebugViewModes` | `0` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.FullscreenMode` | `1` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.GenerateLandscapeGIData` | `True` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.GenerateMeshDistanceFields` | `True` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.HeterogeneousVolumes` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.InstancedDecal.SpawnFootprint` | `0`, `1` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.MSAACount` | `4` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.MeshReductionModule` | `"QuadricMeshReduction"` | `BaseEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.MeshStreaming` | `True` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.MetalComputeParameterSize` | `1024` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.MinScreenRadiusForLights` | `0.01`, `0.02`, `0.03` | `BaseScalability.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.AllowDistanceFieldShadows` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.AmbientOcclusion` | `True` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.AmbientOcclusionQuality` | `1`, `2`, `3` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.CompressLandscapeWeightMaps` | `1` | `DefaultDeviceProfiles.ini`, `DefaultEngine.ini`, `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.DisableVulkanManualVertexFetch` | `1` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.EnableNoPrecomputedLightingCSMShader` | `1` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.EnableStaticAndCSMShadowReceivers` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.FloatPrecisionMode` | `0` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.Forward.EnableLocalLights` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.Oculus.ForceSymmetric` | `1` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.PlanarReflectionMode` | `1` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.ScreenSpaceReflections` | `True` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.ShadingPath` | `1` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.Shadow.CSMShaderCullingMethod` | `0` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.SupportAdaptiveCSF` | `0` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.SupportGPUScene` | `True` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.UseGPUSceneTexture` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Mobile.VirtualTextures` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.MobileContentScaleFactor` | `1`, `1.0`, `1.5`, `2`, `2.0` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.MobileGraphicAdvancedRendering` | `0`, `1` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.MobileGraphicUpscalerQuality` | `2`, `3` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.MorphTarget.Mode` | `0` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.NFF.Supported` | `1` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.NFF.supported` | `1` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.NormalMapsForStaticLighting` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Occlusion.SingleRHIThreadStall` | `1` | `WindowsEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.OcclusionMethod` | `0` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.PoolSizeVRAMPercentage` | `70` | `WindowsEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.RHICmdBypass` | `0` | `BaseEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.RayTracing` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.RayTracing.Shadows` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.ReflectionCapture.FlushCmdList` | `true` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.ReflectionEnvironmentLightmapMixBasedOnRoughness` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.ReflectionMethod` | `1` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.RenderTargetPoolMin` | `100`, `175` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.RuntimeShadowWriter.PhysicalTextureSizeLog2` | `10` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SafeZoneOverrideBottom` | `0.035`, `0.04` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SafeZoneOverrideFoldedBottom` | `-1.0` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SafeZoneOverrideFoldedLeft` | `0.04` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SafeZoneOverrideFoldedRight` | `0.04` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SafeZoneOverrideFoldedTop` | `-1.0` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SafeZoneOverrideLeft` | `-1.0`, `0.04;` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SafeZoneOverrideRight` | `-1.0`, `0.04;` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SafeZoneOverrideTop` | `0.035`, `0.04` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SafeZonePadOverrideBottom` | `true` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SafeZonePadOverrideBottomValue` | `true` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SafeZonePadOverrideTop` | `true` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SafeZonePadOverrideTopValue` | `true` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SelectiveBasePassOutputs` | `True` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SkinCache.CompileShaders` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SkinCache.DefaultBehavior` | `0` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SkinCache.SkipCompilingGPUSkinVF` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.StencilForLODDither` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Substrate.RoughDiffuse` | `0` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Substrate.ShadingQuality` | `2` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Substrate.TileCoord8bits` | `1` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SupportMaterialLayers` | `True` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SupportReversedIndexBuffers` | `False` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.SupportSkyAtmosphereAffectsHeightFog` | `True` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.TranslucentLightingVolume` | `0` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.VelocityOutputPass` | `1` | `DefaultEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.VirtualTextures` | `1`, `True` | `DefaultDeviceProfiles.ini`, `DefaultEngine.ini`, `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Vulkan.DelayAcquireBackBuffer` | `1` | `DefaultDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Vulkan.DepthStencilForceStorageBit` | `1` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Vulkan.DescriptorSetLayoutMode` | `2` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Vulkan.RayTracing.AllowCompaction` | `0` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Vulkan.RayTracing.TLASPreferFastTraceTLAS` | `0` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Vulkan.RobustBufferAccess` | `1` | `DefaultDeviceProfiles.ini`, `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Vulkan.UseChunkedPSOCache` | `0` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.Vulkan.VRSFormat` | `3` | `BaseDeviceProfiles.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |
| `r.setres` | `1280x720` | `WindowsEngine.ini` | Variável de console do renderizador UE 5.3 presente nos pacotes do AION 2. |

## Lista completa dos 110 arquivos `.ini` extraídos

- `Aion2/Config/CallbackMacros.ini`
- `Aion2/Config/ConsoleCommand.ini`
- `Aion2/Config/ConsoleVariablesEditor.ini`
- `Aion2/Config/ConsoleVariablesEmulator.ini`
- `Aion2/Config/ConsoleVariablesGame.ini`
- `Aion2/Config/CookOutSettings.ini`
- `Aion2/Config/DefaultAdvancedInteractiveSystem.ini`
- `Aion2/Config/DefaultAion2EditorPerProjectUserSettings.ini`
- `Aion2/Config/DefaultAionActCPDConfig.ini`
- `Aion2/Config/DefaultAionActContainer.ini`
- `Aion2/Config/DefaultAionDataValidationSetting.ini`
- `Aion2/Config/DefaultBuildConfig.ini`
- `Aion2/Config/DefaultDeviceProfiles.ini`
- `Aion2/Config/DefaultEngine.ini`
- `Aion2/Config/DefaultGame.ini`
- `Aion2/Config/DefaultGamePlatform.ini`
- `Aion2/Config/DefaultGameUserSettings.ini`
- `Aion2/Config/DefaultGraphicsQualityProfiler.ini`
- `Aion2/Config/DefaultInput.ini`
- `Aion2/Config/DefaultMapBudgetProfiler.ini`
- `Aion2/Config/DefaultNCET.ini`
- `Aion2/Config/DefaultNiagara.ini`
- `Aion2/Config/DefaultRuntimeVirtualTextureFeatures.ini`
- `Aion2/Config/DefaultScalability.ini`
- `Aion2/Config/DefaultSplineNetworkSystem.ini`
- `Aion2/Config/FieldExportConfig.ini`
- `Aion2/Config/ImpostorBakerExportConfig.ini`
- `Aion2/Config/NcPlatformSdkSettings.ini`
- `Aion2/Config/NetworkConfig.ini`
- `Aion2/Config/TestConfig.ini`
- `Aion2/Config/Windows/WindowsEngine.ini`
- `Aion2/Plugins/AionActContainer/Config/DefaultAionActContainer.ini`
- `Aion2/Plugins/AndroidPerformance/Config/FilterPlugin.ini`
- `Aion2/Plugins/AppsFlyerSDK/Config/FilterPlugin.ini`
- `Aion2/Plugins/DLSS/Config/FilterPlugin.ini`
- `Aion2/Plugins/FluidFluxNative/Config/BaseFluidFluxNative.ini`
- `Aion2/Plugins/NCAmbience/Config/FilterPlugin.ini`
- `Aion2/Plugins/NCAnimSound/Config/BaseNCAnimSound.ini`
- `Aion2/Plugins/NCAnimSound/Config/DefaultNCAnimSound.ini`
- `Aion2/Plugins/NCAnimSound/Config/FilterPlugin.ini`
- `Aion2/Plugins/NCAnimSound/Config/Localization/NCAnimSoundImportation.ini`
- `Aion2/Plugins/NCAnimSound/Config/Localization/NCAnimSoundInitialization.ini`
- `Aion2/Plugins/NCAutoRecorder/Config/FilterPlugin.ini`
- `Aion2/Plugins/NCIK/Config/DefaultNCIK.ini`
- `Aion2/Plugins/StreamlineCore/Config/BaseStreamlineCore.ini`
- `Aion2/Plugins/StreamlineCore/Config/FilterPlugin.ini`
- `Aion2/Plugins/StreamlineDLSSG/Config/BaseStreamlineDLSSG.ini`
- `Aion2/Plugins/StreamlineDLSSG/Config/FilterPlugin.ini`
- `Aion2/Plugins/StreamlineReflex/Config/BaseStreamlineReflex.ini`
- `Aion2/Plugins/StreamlineReflex/Config/FilterPlugin.ini`
- `Aion2/Plugins/Wwise/Config/BaseWwise.ini`
- `Aion2/Plugins/Wwise/Config/DefaultWwise.ini`
- `Engine/Config/Base.ini`
- `Engine/Config/BaseCompat.ini`
- `Engine/Config/BaseDeviceProfiles.ini`
- `Engine/Config/BaseEngine.ini`
- `Engine/Config/BaseGame.ini`
- `Engine/Config/BaseGameUserSettings.ini`
- `Engine/Config/BaseHardware.ini`
- `Engine/Config/BaseInput.ini`
- `Engine/Config/BaseInstallBundle.ini`
- `Engine/Config/BaseRuntimeOptions.ini`
- `Engine/Config/BaseScalability.ini`
- `Engine/Config/ConfigRedirects.ini`
- `Engine/Config/DefaultEngine.ini`
- `Engine/Config/Layouts/DefaultLayout.ini`
- `Engine/Config/Layouts/UE4ClassicLayout.ini`
- `Engine/Config/VulkanPC/DataDrivenPlatformInfo.ini`
- `Engine/Config/Windows/BaseWindowsEngine.ini`
- `Engine/Config/Windows/DataDrivenPlatformInfo.ini`
- `Engine/Config/Windows/WindowsEngine.ini`
- `Engine/Config/Windows/WindowsGame.ini`
- `Engine/Config/Windows/WindowsInput.ini`
- `Engine/Plugins/2D/Paper2D/Config/BasePaper2D.ini`
- `Engine/Plugins/Animation/ACLPlugin/Config/FilterPlugin.ini`
- `Engine/Plugins/Animation/ControlRig/Config/BaseControlRig.ini`
- `Engine/Plugins/Animation/IKRig/Config/BaseIKRig.ini`
- `Engine/Plugins/Bridge/Config/BaseBridge.ini`
- `Engine/Plugins/Bridge/Config/FilterPlugin.ini`
- `Engine/Plugins/Bridge/Config/FilterPluginLinux.ini`
- `Engine/Plugins/Bridge/Config/FilterPluginMac.ini`
- `Engine/Plugins/Bridge/Config/FilterPluginWin64.ini`
- `Engine/Plugins/Editor/EditorScriptingUtilities/Config/BaseEditorScriptingUtilities.ini`
- `Engine/Plugins/EnhancedInput/Config/BaseEnhancedInput.ini`
- `Engine/Plugins/EnhancedInput/Config/Input.ini`
- `Engine/Plugins/Enterprise/DatasmithContent/Config/BaseDatasmithContent.ini`
- `Engine/Plugins/Enterprise/GLTFExporter/Config/BaseGLTFExporter.ini`
- `Engine/Plugins/Enterprise/GLTFExporter/Config/DefaultGLTFExporter.ini`
- `Engine/Plugins/Enterprise/GLTFExporter/Config/FilterPlugin.ini`
- `Engine/Plugins/Enterprise/VariantManagerContent/Config/BaseVariantManagerContent.ini`
- `Engine/Plugins/Experimental/AnimToTexture/Config/BaseAnimToTexture.ini`
- `Engine/Plugins/Experimental/AnimToTexture/Config/DefaultAnimToTexture.ini`
- `Engine/Plugins/Experimental/FullBodyIK/Config/BaseFullBodyIK.ini`
- `Engine/Plugins/Experimental/StructUtils/Config/BaseStructUtils.ini`
- `Engine/Plugins/Experimental/ToolPresets/Config/BaseToolPresets.ini`
- `Engine/Plugins/FX/Niagara/Config/BaseNiagara.ini`
- `Engine/Plugins/Interchange/Runtime/Config/BaseInterchange.ini`
- `Engine/Plugins/NCSOFT/NCET/Config/WPHLODSetupCommandlets/WPHLODDefaultSettings.ini`
- `Engine/Plugins/Online/OnlineSubsystem/Config/Localization/OnlineSubsystem.ini`
- `Engine/Plugins/Online/OnlineSubsystemSteam/Config/Localization/OnlineSubsystemSteam.ini`
- `Engine/Plugins/Online/OnlineSubsystemUtils/Config/Localization/OnlineSubsystemUtils.ini`
- `Engine/Plugins/OutlinePlugin/Config/BaseOutlinePlugin.ini`
- `Engine/Plugins/RedTechArtTools/Config/BaseRedTechArtTools.ini`
- `Engine/Plugins/RedTechArtTools/Config/DefaultRedTechArtTools.ini`
- `Engine/Plugins/RedTechArtTools/Config/FilterPlugin.ini`
- `Engine/Plugins/Runtime/CommonUI/Config/BaseCommonUI.ini`
- `Engine/Plugins/Runtime/Metasound/Config/BaseMetasound.ini`
- `Engine/Plugins/Runtime/Synthesis/Config/BaseSynthesis.ini`
- `Engine/Plugins/RuntimeVirtualTextureFeatures/Config/BaseRuntimeVirtualTextureFeatures.ini`
- `Engine/Plugins/TraceUtilities/Config/BaseTraceUtilities.ini`
