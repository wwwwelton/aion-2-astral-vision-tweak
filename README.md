# AION 2 Astral Vision Tweak

Instalador gráfico de terminal (**TUI moderna em Textual**) para aplicar perfis de desempenho, PvP massivo e qualidade máxima (baseados no [Astral Vision](https://www.nexusmods.com/aion2/mods/3), presets `PerfMod` e configurações extraídas dos pacotes do cliente UE `5.3.0`) no **AION 2 Global da Steam**.

Gerencia `Engine.ini` (e `GameUserSettings.ini` + `Scalability.ini` nos perfis `7`, `W`, `LI` e `R5`), oferece camada independente em **`DLSS / DLSS 4.5 / FSR [F2]`** separada por família (`Todos` | `DLSS 4.5` | `DLSS` | `FSR` | `DLSS 5 Neural`) com escolha entre **Aplicar INI**, **No Driver NVIDIA** e **In-Game Replace 4.5+**, gera **Steam Launch Options** prontas para copiar, edita outros `.ini` da pasta e mantém backups automáticos com rollback e **atualização OTA do executável**.

---

## Sumário

- [Tutorial: como baixar e instalar](#tutorial-como-baixar-e-instalar)
- [Como usar a interface (atalhos e abas)](#como-usar-a-interface-atalhos-e-abas)
- [Guia rápido: qual perfil escolher?](#guia-rápido-qual-perfil-escolher)
- [Definições de cada perfil (`0` a `7`, `R5`, `LI`, `PT` e `W`)](#definições-de-cada-perfil-0-a-7-r5-li-pt-e-w)
- [Guia das variantes (`TSR`/`TAA`, sombras, nuvens e Lumen)](#guia-das-variantes-tsrtaa-sombras-nuvens-e-lumen)
- [Opções extras (`Opções [F1]`)](#opções-extras-opções-f1)
- [DLSS 4.5, DLSS Clássico, FSR, Swapper e Preset Neural DLSS 5 (`DLSS / DLSS 4.5 / FSR [F2]`)](#dlss-45-dlss-clássico-fsr-swapper-e-preset-neural-dlss-5-dlss--dlss-45--fsr-f2)
- [Steam Launch Options (`Dicas [F6]`)](#steam-launch-options-dicas-f6)
- [Memória da GPU e tecla `N`](#memória-da-gpu-e-tecla-n)
- [Backups, somente leitura e outros `.ini`](#backups-somente-leitura-e-outros-ini)
- [Assinatura digital](#assinatura-digital)
- [Linha de comando, Python e compilação](#linha-de-comando-python-e-compilação)
- [Avisos](#avisos)

---

## Tutorial: como baixar e instalar

### 1. Escolha como baixar

#### Opção A — Executável único (`AstralVision.exe`) — recomendado

**[Baixar AstralVision.exe](https://github.com/wwwwelton/aion-2-astral-vision-tweak/releases/latest/download/AstralVision.exe)**

- Salve o arquivo em uma pasta sua e abra. Não precisa instalar Python.
- Na primeira abertura de cada versão, o programa desempacota seus componentes uma vez em `%LOCALAPPDATA%\AstralVision\runtime\<versão>` e reutiliza essa pasta nas próximas.
- Vindo da versão ZIP (v1.0.81 ou anterior): o **Atualizar** troca o `AstralVision.exe` no mesmo lugar. As DLLs antigas e a pasta `profiles` que ficaram ao lado dele não são mais usadas e podem ser apagadas à mão.
- A versão v1.0.62 e anteriores desempacotavam em uma pasta aleatória do `%TEMP%` a cada abertura, e o Windows Defender as marcava. A atual usa uma pasta fixa. Se o Defender ou o SmartScreen reclamar, confira a assinatura; não desative as proteções do Windows.
- Para conferir a autenticidade antes de abrir:
  ```powershell
  $assinatura = Get-AuthenticodeSignature .\AstralVision.exe
  $assinatura.Status
  $assinatura.SignerCertificate | Format-List Subject, Thumbprint
  ```
  O assinante oficial deve ser `CN=Astral Vision - Release` com thumbprint `C9DED1BED29518F899115B0DB13A5FE46A25DDEA`. Se o SmartScreen bloquear, confirme a assinatura e a origem; não desative SmartScreen/Defender nem use patches para contornar a proteção.
- Em builds locais, o certificado é diferente do oficial. Para autenticar um download do GitHub, compare a assinatura com a impressão digital oficial acima.

### Modos de Upscaler / Unreal Engine 5.3 (`DLSS / DLSS 4.5 / FSR [F2]`)

- **`Aplicar INI` (Engine.ini / UE 5.3):** grava apenas CVars suportadas no `Engine.ini` (`[SystemSettings]`, `[ConsoleVariables]`, `[StreamingSettings]` e DX12); não injeta plugins nem altera binários do jogo.
- **`No Driver NVIDIA` (NVAPI / DRS):** aplica o perfil `Engine.ini` e configura as predefinições de **Super Resolution (`A`–`O` / Mais recente)** e **Frame Generation (`A`/`B`/`C` / Mais recente)** diretamente no perfil oficial `aion2.exe` do driver NVIDIA, sem substituir DLLs do jogo (recomendado com NCGuard).
- **`In-Game Replace 4.5+` (DLSS Swapper integrado):** visível por padrão em `[F2]`, permite escolher o escopo (`Upscaler + Frame Generation`, `Somente Upscaler` ou `Somente Frame Generation`), baixa DLLs oficiais do manifesto `beeradmoore/dlss-swapper`, valida **MD5** e **assinatura Authenticode da NVIDIA**, cria backup `.dlsss` e exige o jogo fechado. *(Opcionalmente, com o switch de opções avançadas ativo em `Opções [F1]`, exibe também o **AMD FSR 4.x Swapper** oficial `GPUOpen FidelityFX-SDK v2.4.0` com validação Authenticode AMD e backup `.fsrbak`.)* **Aviso:** o NCGuard pode bloquear ou sinalizar trocas de DLL na pasta do jogo.
- **`DLSS 5 Neural` [F2]:** selecione o preset e confira a disponibilidade de `No driver`, `No jogo` ou `Ambos`. Se apenas o driver estiver disponível, a alteração fica no perfil NVIDIA. Isso não adiciona renderização neural ao jogo. O Astral não instala intermediários e não contorna o anti-cheat. Se a v1.0.80 deixou o OptiScaler na pasta do jogo, o bloco mostra **Remover OptiScaler do jogo**.
- **`DLSS 5 ao vivo` [F2, bloco 4]:** mostra o DLSS 5 em uma janela acima do jogo, sem mexer na pasta nem no processo do AION 2. Veja [DLSS 5 ao vivo](#dlss-5-ao-vivo).
- **Restauração:** use a opção de restaurar no mesmo bloco de `[F2]`. Se a pasta original estiver ausente, recupere-a e tente novamente. Mantenha `Engine.ini.astral-dlss5-neural-backup.json` ao lado do `Engine.ini` até a restauração terminar.

### Release e OTA

Cada release publica o `AstralVision.exe` diretamente. O botão **Atualizar** baixa o novo executável, confere o certificado oficial, aguarda o aplicativo fechar, substitui o `AstralVision.exe` no mesmo lugar e reabre. A atualização a partir da v1.0.81 e anteriores também funciona.

Use sempre os links de **[Releases](https://github.com/wwwwelton/aion-2-astral-vision-tweak/releases)** ou `latest/download`. Não use DLLs, patches ou arquivos baixados de mirrors para contornar SmartScreen ou o anti-cheat.

#### Opção B — Executar diretamente via código-fonte (Python)

```powershell
git clone https://github.com/wwwwelton/aion-2-astral-vision-tweak.git
cd aion-2-astral-vision-tweak
pip install -r requirements.txt
python astral_vision.py
```

---

### 2. Passo a passo para aplicar seu primeiro perfil

1. **Abra o AION 2 pela Steam pelo menos uma vez** (se ainda não tiver aberto), para o jogo criar a pasta `%LOCALAPPDATA%\AION2\Saved_Steam\Config\Windows\Engine.ini`.
2. **Feche completamente o AION 2 (`AION2.exe`).**
   - Enquanto o jogo estiver aberto, qualquer alteração nos `.ini` é bloqueada por segurança; as abas de leitura (**Diagnóstico [F3]** e **Dicas [F6]**) continuam funcionando.
3. **Execute o `AstralVision.exe`:**
   - Na primeira vez em um PC novo, o Windows SmartScreen pode exibir *"O Windows protegeu o computador"*. Clique em **Mais informações** → **Executar assim mesmo**.
   - Isso acontece porque o executável usa um certificado autoassinado fixo (veja [Assinatura digital](#assinatura-digital)).
4. **Backup inicial e certificado:**
   - Ao abrir com o jogo fechado, o instalador cria automaticamente o arquivo `Engine.ini.original.bak` ao lado do `Engine.ini` original.
   - Se desejar remover futuros avisos do SmartScreen neste usuário Windows, aceite instalar o certificado público no aviso inicial (ou depois na aba **Segurança**). Se preferir, escolha **Mais tarde** — todas as funções funcionam normalmente sem instalar o certificado.
5. **Escolha e instale um perfil:**
   - No painel esquerdo **Perfis (0-7, W)**, os perfis já aparecem organizados e expandidos em 3 grupos:
     - **Desempenho & PvP:** `0- PerfMod` (4 tiers), `PT- Potato Mode` (3 variantes), `W- Mass PvP Max Vision` e `LI- CPU Low IPC Tunning`
     - **Qualidade & Realismo:** `6- Clear Visuals`, `7- Ultra Realistic` e `R5- RTX 5070 Ultra Smooth`
     - **Perfis Clássicos (1-5):** `1- Very Low`, `2- Default`, `3- Normal`, `4- High` e `5- Very High`
   - Clique ou use as setas para expandir um perfil (`Enter` / `Espaço` abre variantes) e leia a descrição exibida logo abaixo da árvore.
   - Clique em **Instalar [I]** ou pressione a tecla **`I`**. Só um perfil fica ativo por vez: instalar outro substitui o anterior limpo a partir do backup original.
6. **Ajustes finais opcionais e inicialização:**
   - Marque opções extras na aba **Opções [F1]** (se necessário).
   - Se usar GPU NVIDIA RTX ou AMD Radeon, configure Upscaler e Frame Generation separados em **DLSS / DLSS 4.5 / FSR [F2]** (escolhendo entre `Aplicar INI`, `No Driver NVIDIA` ou `In-Game Replace 4.5+`).
   - Na aba **Dicas [F6] → Steam Launch Options**, escolha o preset do seu processador, clique em **Copiar** e cole em **Steam > AION 2 > Propriedades > Geral > Opções de inicialização**.
   - Inicie o jogo normalmente pela Steam.

---

## Como usar a interface (atalhos e abas)

A interface principal em **Textual** configura UTF-8 no console do Windows (`CP 65001`) automaticamente (evitando caracteres quebrados mesmo ao abrir com dois cliques no `conhost.exe`) e funciona tanto com **mouse** quanto com **teclado**:

| Tecla / Aba | Ação |
|---|---|
| `Setas` / `Enter` / Mouse | Navega pelos grupos em **Perfis** (`Desempenho & PvP`, `Qualidade & Realismo`, `Perfis Clássicos (1-5)`) e expande variantes |
| `I` | Instala o perfil/variante selecionado na árvore |
| `F1` | Aba **Opções**: ativa/desativa ajustes extras fora dos perfis ou combinados a eles; possui switch *Mostrar opções duplicadas / experimentais* (que também libera o **AMD FSR 4.x Swapper** em `F2`) |
| `F2` | Aba **DLSS / DLSS 4.5 / FSR**: filtra por família (`Todos` \| `DLSS 4.5` \| `DLSS` \| `FSR`), separa Upscaler e Frame Generation (`Off` / `DLSS FG 2x–6x` / `FSR FI 2x`), tem o **DLSS 5 ao vivo** no bloco 4 e permite aplicar via **Aplicar INI**, **No Driver NVIDIA** (NVAPI/DRS `aion2.exe`) ou **In-Game Replace 4.5+** (DLSS Swapper com escopo `Upscaler + Frame Generation`, `Somente Upscaler` ou `Somente Frame Generation`, manifesto oficial e restauração `.dlsss`) |
| `F3` | Aba **Diagnóstico**: consulta versões/caminhos das DLLs `nvngx*`/`sl.*`/`amd_fidelityfx*` do processo aberto ou busca chaves de combate nos `.ini` (somente leitura) |
| `F4` | Aba **Avançado**: visualiza e edita chaves escalares existentes em outros `.ini` da pasta (`GameUserSettings.ini`, `Scalability.ini`, `Input.ini`), com backup por arquivo |
| `F5` | Aba **Backups**: lista backups disponíveis (`original.bak`, manuais e até 10 `-auto` recentes), cria backup (`B`), restaura selecionado (`R`) e alterna somente leitura (`P`) |
| `F6` | Aba **Dicas**: lê os guias do app e copia **Steam Launch Options** ou textos inteiros para a área de transferência |
| `F7` | Aba **Windows**: ativa o **Modo Turbo / Monitor de Foco AION 2** em 2º plano + Startup (somente ele troca o plano de energia para o máximo + GPU NVIDIA Máxima enquanto o AION 2 está em foco, restaurando ao sair do foco), faz diagnóstico do PC e aplica/desfaz otimizações globais do Windows com backup JSON mantendo o plano de energia atual original (prepara Desempenho Máximo com Core Parking OFF, configura `AION2.exe` em prioridade **Alta/High** via IFEO, ativa HAGS e MMCSS Games; switches de **HVCI/Isolamento de Núcleo** e **mitigações Spectre/Meltdown** são opt-in/desmarcados por padrão) |
| Aba **Segurança** | Exibe status da assinatura digital do `.exe` e permite **Instalar** ou **Remover** o certificado confiável no usuário atual |
| **Atualizar** (OTA) | `Ctrl+P → Atualizar (OTA)` baixa a versão oficial, verifica a assinatura e reinicia o aplicativo. |
| `P` | Alterna `Engine.ini` como **somente leitura** |
| `B` | Cria um backup manual com timestamp do `Engine.ini` |
| `R` | Restaura o backup selecionado na aba **Backups [F5]** |
| `U` | **Desinstala tudo**: restaura o `Engine.ini.original.bak` e remove overrides aplicados em `GameUserSettings.ini` e `Scalability.ini` |
| `Q` | Sair do programa (`Ctrl+P` abre paleta de comandos para trocar tema ou salvar screenshot SVG) |

> **Nota sobre o modo fallback (sem Textual):** caso execute `python astral_vision.py` em um ambiente Python sem a biblioteca `textual` instalada, o programa abre automaticamente uma **TUI ANSI simples**, na qual os perfis são acionados diretamente por teclas `0`–`7` e `W`, `8` abre o menu DLSS, `9` Diagnóstico, `I` Outros INIs, `C` Assinatura e `D` Dicas.

---

## Guia rápido: qual perfil escolher?

| Seu objetivo / Hardware | Perfil recomendado | Por quê |
|---|---|---|
| **PC muito fraco / gráfico integrado (Potato Mode)** | `PT- Potato Mode / Potato Mode (Reddit)`, `Semi-Potato` ou `Potato-Massive` | Desliga sombras, AO, pós-processamento e materiais; `Semi-Potato` melhora texturas (`MipMapLODBias=1`, `8x` AF) e `Potato-Massive` combina Potato + visão `10x` para ver players/mobs distantes sem lag em multidões |
| **Máximo de FPS possível** em GPU/CPU fraca | `0- PerfMod / Tier 1 - MaxPerf` (ou `1- Very Low / TSR`) | Desliga sombras, Lumen, nuvens, neblina e pós-processamento pesado; `Tier 1` também corrige cache PSO, streaming e corta rigs de terceiros |
| **Melhor equilíbrio** (imagem nítida + FPS alto) | `0- PerfMod / Tier 2 - Balanced Sharp` | Mantém texturas sem redução (`MipBias=0`, `16x` AF), sombras CSM `1024 px` suaves e HZB AO, superando o *Very Low* nativo |
| **Visual alto / Ultra em GPU de 8 GB VRAM** | `0- PerfMod / Tier 3 - Ultra (8GB VRAM)` | Mantém Lumen, VSM, nuvens e texturas `16x`, mas corta buffers de VRAM para caber dentro de 8 GB |
| **Visual Ultra fluido em GPU de 12 GB+ VRAM** | `0- PerfMod / Tier 3 - Ultra (BudgetFix)` | Mantém Lumen, VSM `4096` páginas e nuvens sem oversampling `@Cine`, corrigindo trava de streaming e cache PSO |
| **PvP massivo / cercos com visão máxima (`10x`)** | `W- Mass PvP Max Vision` | Visão `10x` e máximo de jogadores visíveis (sem limite `MeshVisible`), animações paralelas (`a.ParallelAnim*=1`), sem sombras/Lumen/nuvens e preservando efeitos de combate |
| **Modularidade clássica** (escolher Lumen, sombras e nuvens à mão) | `3- Normal`, `4- High` ou `5- Very High` | Permite combinar `Lumen ON/OFF`, `Astral/Default Shadows`, `Astral/Volumetric Clouds` e `TSR/TAA` |
| **Só limpar efeitos borrados do visual padrão** | `6- Clear Visuals` | Mantém iluminação e sombras originais do jogo; desliga apenas DoF, Motion Blur, granulação e aberração cromática |
| **RTX 5070 12 GB — máxima qualidade + fluido sem stutter + visão máx.** | `R5- RTX 5070 Ultra Smooth` | Lumen GI/Reflections + VSM otimizados p/ 12 GB VRAM, **DLSS 4.5 (310.6+, Modelo K) + FG 2x + Reflex ON**, anti-stutter completo (streaming amortizado, PSO async, GC paralelo) e visão máxima de mobs/NPCs/players (`6000/140/-1`) |
| **Xeon E5-2699 v3 / X99 (muitos núcleos, baixo IPC)** | `LI- CPU Low IPC Tunning` | Anti-stutter dedicado p/ PCIe 3.0/DDR4-2133 (streaming amortizado, PSO async, GC paralelo nos 18 núcleos), trava `Scalability.ini` contra pets/IK/ragdoll e preserva visão máxima de players (`6000/140/-1`) |
| **Qualidade fotográfica / capturas / PC topo de linha** | `7- Ultra Realistic` (+ `Ultra Realistic DLSS (310.6)` em `F2` ou `[DL]` em `F1`, modelo `M`) | Aplica configurações `@Cine` da UE 5.3 + cliente AION 2 (`MaterialQualityLevel=4`, `AIS`, `FluidFlux`, `HairStrands.DeepShadow=1`, Lumen Cinematic); alto custo de GPU |

---

## Definições de cada perfil (`0` a `7`, `R5`, `LI`, `PT` e `W`)

| Perfil | Tipo | Arquivos modificados | Resumo técnico |
|---|---|---|---|
| **0. PerfMod** | 4 presets (`Tier 1`, `Tier 2`, `Tier 3 8GB`, `Tier 3 BudgetFix`) | `Engine.ini` | Otimizações UE 5.3 + AION 2: corrige bug `ShaderPipelineCache`, streaming assíncrono, pool automático e cortes escalonados |
| **1. Very Low** | 2 variantes (`TSR`, `TAA`) | `Engine.ini` | Denoisers, SSR, DFAO, VSM, sombras de grama/terreno e `HairStrands` desativados |
| **2. Default** | 2 variantes (`TSR`, `TAA`) | `Engine.ini` | Desliga Nanite, Lumen, DFAO e nuvens volumétricas; mantém `SSR.Quality=2` e sombras tradicionais estáveis |
| **3. Normal** | 16 variantes combináveis | `Engine.ini` | Sem Nanite/cabelo; combina `Lumen ON/OFF`, `Astral/Default Shadows`, `Astral/Volumetric Clouds` e `TSR/TAA` |
| **4. High** | 16 variantes combináveis | `Engine.ini` | Habilita **Nanite** contra pop-in em GPUs modernas, mantendo escolhas de Lumen, sombras, nuvens e AA |
| **5. Very High** | 8 variantes combináveis | `Engine.ini` | **Lumen + Nanite ativos**, controle de cabelo/sombras de contato devolvido ao jogo e reflexos até roughness `0,4` |
| **6. Clear Visuals** | Único | `Engine.ini` | Remove apenas Depth of Field, Motion Blur, granulação e aberração cromática, com ajuste de pools |
| **7. Ultra Realistic** | Bundle `@Cine` completo | `Engine.ini`, `GameUserSettings.ini`, `Scalability.ini` | Lumen Cinematic, VSM 8/8, `MaterialQualityLevel=4`, vegetação/grama densas, AIS 1024 px, FluidFlux, TSR + FG 3x |
| **R5. RTX 5070 Ultra Smooth** | Bundle 12 GB Blackwell | `Engine.ini`, `GameUserSettings.ini`, `Scalability.ini` | Texturas `@Cine` (pool até 8 GB), Lumen + VSM 2048, DLSS 4.5 Modelo K + FG 2x, anti-stutter e visão máxima (`6000/140/-1`) |
| **LI. CPU Low IPC Tunning** | Bundle Xeon / X99 anti-stutter | `Engine.ini`, `GameUserSettings.ini`, `Scalability.ini` | Streaming amortizado, PSO async, GC paralelo, trava de `Scalability.ini` e visão máxima de players sem sobrecarga de CPU |
| **PT. Potato Mode** | 3 variantes (`Potato Mode`, `Semi-Potato`, `Potato-Massive`) | `Engine.ini` | Base comunitária do Reddit `r/Aion2` sem sombras/AO/efeitos/AA (`Semi-Potato` melhora texturas; `Potato-Massive` adiciona Mass Combat `10x` + corte de rigs/CPU para multidões) |
| **W. Mass PvP Max Vision** | Bundle PvP UE 5.3 + AION 2 | `Engine.ini`, `GameUserSettings.ini`, `Scalability.ini` | Visão `10x`, máximo de players, `a.ParallelAnim*=1`, PSO fix e corte de rigs/sombras/Lumen para 1% lows altos |

---

### `0- PerfMod` (4 tiers prontos)

Baseado nos presets `PerfMod` integrados da pasta de perfis. Todos os 4 tiers compartilham:
- **Correção de shader cache e streaming:** ativa `r.ShaderPipelineCache.Enabled=1` (`StartupMode=3`), `r.PSOPrecaching=1` e `r.D3D12.PSO.DriverOptimizedDiskCache=1` em `[/Script/Engine.RendererSettings]`, contornando o typo `U+200B` do `DefaultEngine.ini` do cliente Windows; suaviza registro no World Partition (`s.LevelStreamingActorsUpdateTimeLimit=2.5`, `s.LevelStreamingComponentsRegistrationGranularity=5`) e remove trava de 1 textura por frame (`AmortizeCPUToGPUCopy=0`, `MaxNumTexturesToStreamPerFrame=0`).
- **Orçamento dinâmico automático (`r.Streaming.PoolSize=-1`):** o instalador **não** sobrescreve `r.Streaming.PoolSize` nem `PoolSizeVRAMPercentage` nos perfis `0-` e `W-` (a menos que você ative `N` explicitamente), preservando os cálculos automáticos por porcentagem de VRAM de cada tier.
- **Corte de sobrecarga de CPU de outros personagens:** desabilita ControlRigs secundários de corpo/capa/calça/arma, pets, IK, colisão de malha, Flux e ragdoll em terceiros (`ControlRig*=false`, `PetSpawn.Count=0`, `IK.Count=0`, `Ragdoll.Enable=false`), preservando a aparência do seu próprio personagem.

Definição de cada Tier:

1. **[Tier 1 - MaxPerf](0-%20PerfMod/Tier%201%20-%20MaxPerf/Engine.ini)** (*Lowest+ — máximo FPS e 1% lows*):
   - Desliga totalmente sombras (`r.ShadowQuality=0`, `r.Shadow.Virtual.Enable=0`, `MaxCascades=0`), Lumen GI/Reflections, DFAO, neblina/nuvens volumétricas, SSR (`0`), DoF, bloom, `HairStrands` e AIS/FluidFlux (`WaveUpdateFramerate=5`).
   - Usa `r.MaterialQualityLevel=0`, `r.DetailMode=0`, `r.SceneColorFormat=3`, `r.MaxAnisotropy=4`, `r.Streaming.MipBias=1` (pool máx. `3072 MB` a 50%), `wp.Runtime.LoadingRangeRatio=0.65`, `MeshVisible.Count=30` e orçamento dinâmico de animação entre `2–5 ms` (`MaxTickRate=30`).
2. **[Tier 2 - Balanced Sharp](0-%20PerfMod/Tier%202%20-%20Balanced%20Sharp/Engine.ini)** (*Best Trade-Off — imagem nítida + FPS alto*):
   - Mantém texturas sem perda de nitidez (`r.Streaming.MipBias=0`, `r.MaxAnisotropy=16`, `r.VT.MaxAnisotropy=16`, pool até `4096 MB` a 60%), `r.MaterialQualityLevel=1` e `HZB AO` (`r.AOQuality=1`, `r.ResolveAO.UseHZB=1`) com Lumen, SSR e neblina/nuvens desligados.
   - Usa sombras CSM 3 cascatas `1024 px` suaves (`r.ShadowQuality=3`, `CapsuleShadows=1`) em vez de VSM pesado, bloom sutil (`BloomQuality=2`) sem DoF/motion blur/CA/grain, `MeshVisible.Count=60` e orçamento dinâmico `2,5–7 ms`.
3. **[Tier 3 - Ultra (8GB VRAM)](0-%20PerfMod/Tier%203%20-%20Ultra%20%288GB%20VRAM%29/Engine.ini)** (*Ultra seguro para placas de 8 GB*):
   - Preserva **Lumen GI**, **Lumen Reflections**, **Virtual Shadow Maps**, **Volumetric Clouds**, **Volumetric Fog** e texturas `MipBias=0` / `16x` AF, enquanto reduz buffers pesados de VRAM para evitar estourar 8 GB: `r.SceneColorFormat=3` (32 bits), pool de texturas limitado a `3072 MB` (55%), `MaxPhysicalPages=2048`, `SurfaceCache.AtlasSize=1024`, `VolumetricFog.GridPixelSize=16` e VSM SMRT reduzido (`4/2` direcional, `2/1` local). Ideal para parear com preset interno **High / Very High**.
4. **[Tier 3 - Ultra (BudgetFix)](0-%20PerfMod/Tier%203%20-%20Ultra%20%28BudgetFix%29/Engine.ini)** (*Ultra + Engine Budget Fixes para 12 GB+ VRAM*):
   - Mantém fidelidade equivalente ou mais nítida que o *Very High* padrão (Lumen completo, VSM com `4096` páginas e `2048 px`, nuvens/neblina volumétricas, `SurfaceCache.AtlasSize=2048`, texturas `MipBias=0` / `16x` AF e pool até `6144 MB` a 70%), removendo o excesso invisível `@Cine` (`TraceMeshSDFs=0`, nuvens `Mode=0`, sem DoF/CA/grain/SSMB) e aplicando os mesmos ajustes de streaming/PSO/rigs. Ideal para parear com preset interno **Very High**.

---

### `1- Very Low` (`TSR (Recommended)` / `TAA`)

Voltado para máxima compatibilidade em placas de entrada ou antigas (sem alterações em `GameUserSettings.ini` ou `Scalability.ini`).
- Desativa denoisers temporais de iluminação/reflexos/sombras, `r.SSR.Quality=0`, `r.DistanceFieldAO=0`, `r.GTAO.*=0`, `r.Shadow.Virtual.Enable=0`, sombras de altura/paisagem/grama (`grass.DisableDynamicShadows=1`), `r.Nanite=0`, `r.Lumen.*=0`, `r.HairStrands.*=0` e `r.HeterogeneousVolumes.*=0`.
- Escolha **`TSR (Recommended)`** para reconstrução temporal mais definida ou **`TAA`** para suavização temporal tradicional.

---

### `2- Default` (`TSR (Recommended)` / `TAA`)

Configuração intermediária estável focada em eliminar oscilações sem ligar recursos pesados:
- Desativa DFAO/GTAO, `r.Nanite=0`, `r.Lumen.*=0`, `r.VolumetricCloud=0`, `r.VolumetricFog=0`, `r.HairStrands.*=0` e VSM (`r.Shadow.Virtual.Enable=0`), preservando **`r.SSR.Quality=2`** e sombras estáveis baseadas em CSM (`r.Shadow.CSMCaching=1`).

---

### `3- Normal` (16 variantes)

Base balanceada que desliga `Nanite` e `HairStrands`, melhora a estabilidade das sombras/AO (mantendo `r.SSR.Quality=2`) e abre as combinações completas de variantes:
- **`Lumen ON` vs `Lumen OFF`**
- **`Astral Shadows` vs `Default Shadows`**
- **`Astral Clouds` vs `Volumetric Clouds`**
- **`TSR (Recommended)` vs `TAA`**

> Se perder FPS em outros perfis ou quiser ajustar apenas o que pesa mais na sua placa, `3- Normal` costuma ser o ponto de partida mais flexível do pacote clássico.

---

### `4- High` (16 variantes)

Semelhante às combinações de `3- Normal` (`Astral/Default Shadows`, `Lumen ON/OFF`, `Astral/Volumetric Clouds`, `TSR/TAA`), porém **sem desativar o Nanite** — mantendo o **Nanite ativo** para reduzir pop-in de geometria em GPUs modernas (RTX / RDNA recentes), com maior custo em placas antigas.

---

### `5- Very High` (8 variantes)

Preserva **Lumen e Nanite ativos**, não força os cortes de **`HairStrands`** nem de **sombras de contato** (deixando o jogo controlá-los conforme a qualidade selecionada) e amplia o alcance de roughness dos reflexos Lumen para **`0,4`** (`r.Lumen.Reflections.MaxRoughnessToTrace=0.4`), além das otimizações de nitidez e escolha entre `Astral/Default Shadows`, `Astral/Volumetric Clouds` e `TSR/TAA`.

> Nota para perfis `2`–`5`: nas variantes `Default Shadows`, as sombras usam até 8 raios SMRT e 4 amostras locais (contra 0 forçado em `Astral Shadows`). A eficácia visual depende do suporte da build do jogo.

---

### `6- Clear Visuals`

Perfil único ([6- Clear Visuals/Engine.ini](6-%20Clear%20Visuals/Engine.ini)) para quem quer manter a estética padrão do jogo intacta, removendo apenas filtros que borram ou sujam a imagem:
- Zera `r.DepthOfFieldQuality=0`, `r.MotionBlurQuality=0`, `r.SceneColorFringeQuality=0`, `r.FilmGrain=0` e `r.Tonemapper.GrainQuantization=0`.
- Define pools moderados (`r.Streaming.LimitPoolSizeToVRAM=1`, `r.VT.PoolSizeScale=0.5`, `r.RenderTargetPoolMin=200`, `r.Shadow.Virtual.MaxPhysicalPages=2048`, `r.LumenScene.SurfaceCache.AtlasSize=2048` e `[TextureStreaming] PoolSizeVRAMPercentage=50`), ajustados automaticamente pelo detector de VRAM do instalador (salvo com `N` marcado).

---

### `7- Ultra Realistic` (bundle `@Cine` UE 5.3 + AION 2)

O perfil `7` é independente dos perfis antigos e grava um conjunto coordenado em três arquivos — [Engine.ini](7-%20Ultra%20Realistic/Engine.ini), [GameUserSettings.ini](7-%20Ultra%20Realistic/GameUserSettings.ini) e [Scalability.ini](7-%20Ultra%20Realistic/Scalability.ini) — derivado diretamente das seções `@Cine` de `BaseScalability`/`DefaultScalability`/`DefaultEngine` extraídas do cliente AION 2:

- **Materiais, cabelo e renderização do cliente AION 2:** `r.MaterialQualityLevel=4`, `r.DetailMode=3`, `r.SceneColorFormat=4`, `fx.Niagara.QualityLevel=4`, `r.HairStrands.DeepShadow=1` + `VisibilityPPLL=1` + SkyAO/SkyLighting, água single-layer nível `3`, **AIS** (folhagem, água e água simples interativas em `RTSize=1024`, `ChangeFieldSize=8000`, `ChangeUpdateFrames=60`) e **FluidFlux** (`UseWetCausticsDecal=1`, `WaveUpdateFramerate=60`).
- **Iluminação e reflexos `@Cine`:** Lumen Cinematic (`DownsampleFactor=8`, `TracingOctahedronResolution=16`, `RadianceCache` 32/48, orçamento `1000` probes, HZB full-res, 3 passes espaciais, `SurfaceCache.AtlasSize=4096`), `r.AOQuality=2` / `AmbientOcclusion.QualityLevel=4`, `SSR.Quality=3` full-res, reflexos até roughness `0,4` inclusive na vegetação e reflexão de alta qualidade na primeira camada translúcida (`FrontLayer`).
- **Sombras, vegetação e distância:** VSM `4096 px` em cache com SMRT `8/8` (e `8` amostras por raio), `Nanite.MaxPixelsPerEdge=1` / `8388608` clusters; densidade de vegetação e grama `1`, `foliage.LODDistanceScale=4`, culling `3x`, `foliage.MinLOD=-1`, `DitheredLOD=1` e `grass.DisableDynamicShadows=0`; `r.ViewDistanceScale=2` (`O` permite pedir `10x`).
- **Atmosfera e imagem:** nuvens volumétricas `@Cine` (`Mode=1`, 384 amostras, 3 cascatas de sombra), neblina volumétrica `GridPixelSize=8`, `GridSizeZ=128`, `Tonemapper.Quality=5`, `BloomQuality=5`, `SSMB.Quality=4`, `Tonemapper.Sharpen=0.2`, sem aberração cromática, motion blur ou DoF.
- **Anti-aliasing e geração de quadros:** solicita **TSR + Streamline DLSS-G 3x** (`r.AntiAliasingMethod=4`, `r.NGX.DLSS.Enable=0`, `r.Streamline.DLSSG.Enable=1`, `FramesToGenerate=2`, `t.Streamline.Reflex.Mode=1`), preservando a escala de resolução definida no jogo.
  - **Quer usar DLSS 4.5 em cima do perfil `7`?** Após instalar o `7- Ultra Realistic`, vá até **DLSS [F2]** e aplique o preset **`Ultra Realistic DLSS (310.6)`** (`Quality`, Modelo `M`, `FG 3x`, `bAllowOTAUpdate=True`), ou marque `[DL]` em **Opções [F1]**. *(Nota: o NVIDIA App confirma Reconstrução de raios como não compatível no AION 2.)*
- **INIs complementares, limpeza e segurança:** mescla `[ScalabilityGroups]` em nível `4` (`Cine`) no `GameUserSettings.ini` sem tocar em resolução, áudio, HDR, VSync ou controles (`sg.CloudQuality` e `sg.ModelQuality` só recebem override se já existirem no cliente). Ao confirmar `7`, o instalador limpa a camada DLSS anterior e desmarca `A`, `G`, `H`, `J`, `K` e `T`, salvando backups atômicos `*.astral-ultra-backup-*` para restauração completa ao trocar de perfil, restaurar (`R`) ou desinstalar (`U`).

> **Limites do perfil 7:** o nível `Cinematic` da UE 5.3 foi projetado para Movie Render Queue e tem custo pesado de GPU/VRAM; não força hardware ray tracing, path tracing, LOD0 global nem piscina de VRAM ilimitada. No cliente, FG com TSR pode exigir que DLSS ou FSR esteja selecionado no menu interno do jogo.

---

### `R5- RTX 5070 Ultra Smooth` (12 GB VRAM — Qualidade Máxima + Sem Stuttering + Visão Máxima)

Projetado especificamente para a **NVIDIA GeForce RTX 5070 (12 GB GDDR7 Blackwell)** combinando [Engine.ini](R5-%20RTX%205070%20Ultra%20Smooth/Engine.ini), [GameUserSettings.ini](R5-%20RTX%205070%20Ultra%20Smooth/GameUserSettings.ini) e [Scalability.ini](R5-%20RTX%205070%20Ultra%20Smooth/Scalability.ini):
- **Qualidade Ultra com texturas `@Cine`:** `sg.TextureQuality=4`, `MaterialQualityLevel=4`, `SceneColorFormat=4`, texturas `MipBias=0` / `16x` AF, `r.VT.PoolSizeScale=2.0`, `DropNonRenderedTerrainTexture=false`, Lumen GI & Reflections (`DownsampleFactor=16`, Surface Cache `2048`), Virtual Shadow Maps (`MaxPhysicalPages=2048`, SMRT `4×2`, `ExcludeWPO=1` contra stutter de vento), vegetação densa, nuvens volumétricas (`128` amostras), AIS/FluidFlux (`512 px / 30 Hz`) e HairStrands sem DeepShadow pesado.
- **DLSS 4.5 (`310.6` / `310.9.16+`) nativo pronto:** `Quality (66,67%)`, **Modelo K (`Preset=11`; M em Performance e L em Ultra Performance)**, **FG 2x** (`FramesToGenerate=1`), **Reflex ON** e `bAllowOTAUpdate=True` (você pode ajustar FG 3x/4x ou desligar depois na aba `DLSS / FSR [F2]`).
- **Anti-stuttering completo:** streaming CPU→GPU amortizado (`AmortizeCPUToGPUCopy=1`, `MaxNumTexturesToStreamPerFrame=4`, `FramesForFullUpdate=2` travados em `[TextureQuality@Cine]`/`@3`), pool dedicado de até **8 GB** para texturas dentro dos 12 GB (`MaxPoolSizeMB=8192`, `Percentage=0.75`, `r.PoolSizeVRAMPercentage=70`, `LoadingRangeRatio=1.0`), PSO assíncrono (`BatchTime=1.5`, `ProxyCreationWhenPSOReady=1`), GC paralelo (`120s`), ObjectPools (`120s`) e `a.ParallelAnim*=1`.
- **Máxima visão de mobs, NPCs e players:** `ServerVisible=2500/6000`, `MeshVisible=140`, `NormalNPC=-1`, `SkeletalMeshLODRadiusScale=1.5`, `SkeletalMeshLODBias=0`, `r.ViewDistanceScale=5.0` e `r.EmitterSpawnRateScale=1` travados também no `Scalability.ini`.

---

### `LI- CPU Low IPC Tunning`

Em **Desempenho & PvP**, selecione LI e confirme o backup dos três INIs. Voltado para **Xeon E5-2699 v3 + X99** (PCIe 3.0 / DDR4-2133 / baixo IPC), combina cortes agressivos de CPU com correções específicas contra stuttering:
- **Anti-stuttering (X99 / UE 5.3):** amortização de cópia CPU→GPU (`AmortizeCPUToGPUCopy=1`, `MaxNumTexturesToStreamPerFrame=2` em `Engine.ini` e `[TextureQuality@3]`), PSO assíncrono (`BatchTime=1.5`, `ProxyCreationWhenPSOReady=1`), Garbage Collection paralelo nos 18 núcleos (`gc.AllowParallelGC`, `MultithreadedDestructionEnabled`, `IncrementalBeginDestroyEnabled`, purga a cada `120s`), ObjectPools de personagens/malhas com limpeza espaçada (`120s`), `s.LevelStreamingActorsUpdateTimeLimit=1.5` e `r.GTSyncType=0` sem conflito com Reflex.
- **Trava real do `Scalability.ini`:** sobrescreve todas as chaves de `[MassiveGameQuality@Cine]`, `[ViewDistanceQuality@Cine]`, `[TextureQuality@3]` e `[EffectsQuality@0/1]` para impedir que `DefaultScalability.ini` reative pets (`25`), IK (`30`), colisões (`30`), ragdoll e `LoadingRangeRatio=1.5` em tempo de execução.
- **Visibilidade de combate preservada:** mantém o máximo do [catálogo](docs/AION2_UE53_CVARS.md) para personagens (`ServerVisible=2500/6000`, `MeshVisible=140`, `NormalNPC=-1`, `SkeletalMeshLODBias=0`, `r.EmitterSpawnRateScale=1`), enquanto reduz custo de cenário estático (`r.ViewDistanceScale=2.0`, `LoadingRangeRatio=0.85`, `StaticMeshLODDistanceScale=3.0`, `HLOD=0.5`, `DetailMode=0`, `Nanite.MaxPixelsPerEdge=6`) e libera `fx.Budget.GameThreadConcurrent=16`.

LI remove T, @C, CPU, L, M, presets Mass e distâncias incompatíveis após confirmação. Para comparar com W, repita três vezes o mesmo trajeto em cidade e PvP, sem geração de quadros, após aquecer o cache. Desinstale para restaurar os originais.

### `PT- Potato Mode` (Reddit `r/Aion2`, `Semi-Potato` e `Potato-Massive`)

Baseado no preset comunitário [Potato Mode Graphics no Reddit (`r/Aion2`)](https://www.reddit.com/r/Aion2/comments/1p3sac3/potato_mode_graphics/), voltado para PCs muito fracos, notebooks, gráficos integrados ou combate massivo extremo. Todas as variantes desligam sombras (`r.ShadowQuality=0`, `MaxCascades=0`, `DistanceFieldShadowing=0`, `ContactShadows=0`), Ambient Occlusion (`r.AOQuality=0`, `r.SSAO=0`), anti-aliasing e filtros de pós-processamento (`MotionBlur`, `DoF`, `Bloom`, `LensFlare`, `FilmGrain`, `Refraction`, `PostProcessQuality=0`), mantêm `MaterialQualityLevel=0` e nitidez/saturação (`r.Tonemapper.Sharpen=1`, `r.Tonemapper.Saturation=2.0`):

1. **[Potato Mode (Reddit)](PT-%20Potato%20Mode/Potato%20Mode%20%28Reddit%29/Engine.ini):** fiel ao post original, com partículas mínimas (`r.ParticleLODBias=10`) e texturas mínimas (`r.Streaming.PoolSize=0`, `r.TextureQualityReduction=1`, `r.MipMapLODBias=3`, `r.MaxAnisotropy=4`, `r.Streaming.UseAllMips=0`).
2. **[Semi-Potato (Better Textures)](PT-%20Potato%20Mode/Semi-Potato%20%28Better%20Textures%29/Engine.ini):** mantém todos os cortes de sombras, efeitos, AO e partículas do Potato Mode, mas melhora a nitidez das texturas (`r.MipMapLODBias=1`, `r.TextureQualityReduction=0`, `r.MaxAnisotropy=8`, `r.VT.MaxAnisotropy=8`, `r.Streaming.PoolSize=-1` dinâmico e streaming sem trava de 1 textura por frame).
3. **[Potato-Massive (Mass Combat)](PT-%20Potato%20Mode/Potato-Massive%20%28Mass%20Combat%29/Engine.ini):** combina os cortes extremos de GPU do Potato Mode (sem sombras/Lumen/AO/nuvens/grama) com **Mass Combat para ver players e mobs distantes sem lag em multidões**: visão `10x` (`r.ViewDistanceScale=10.0`, `r.SkeletalMeshLODRadiusScale=2.0`, `wp.Runtime.LoadingRangeRatio=1.0` para evitar picos de RAM), **sem limite `g.OptimizeChar.MeshVisible.Count`**, preserva emissores de combate (`r.EmitterSpawnRateScale=1`, `r.ParticleLODBias=2`), teto seguro de streaming (`MaxPoolSizeMB=3072`), corrige PSO cache/streaming, ativa animações paralelas (`a.ParallelAnim*=1`) e corta ControlRigs/pets/IK/colisão/ragdoll de terceiros + Reflex ON / VSync OFF. *(Dica no jogo: deixe **View Distance**, **Mass Combat Quality** e **Character Quality** no máximo; evite ligar `[X]` ou `[M]` junto deste perfil.)*

---

### `W- Mass PvP Max Vision` (UE 5.3 + AION 2)

Perfil dedicado a **PvP massivo e cercos com distância máxima (`10x`) e máximo de jogadores visíveis**, mantendo frametime / *1% lows* estáveis em três arquivos ([Engine.ini](W-%20Mass%20PvP%20Max%20Vision/Engine.ini), [GameUserSettings.ini](W-%20Mass%20PvP%20Max%20Vision/GameUserSettings.ini) e [Scalability.ini](W-%20Mass%20PvP%20Max%20Vision/Scalability.ini)):

- **Visão e visibilidade máxima de players:** `r.ViewDistanceScale=10.0`, `r.SkeletalMeshLODRadiusScale=2.0`, `r.SkeletalMeshLODBias=0`, `r.StaticMeshLODDistanceScale=0.5`, `wp.Runtime.LoadingRangeRatio=1.25`, `[ViewDistanceQuality@Cine]` + `sg.ViewDistanceQuality=4` e `sg.ModelQuality=3` (no `GameUserSettings.ini`), **sem limite artificial de `g.OptimizeChar.MeshVisible.Count`** e mantendo **`r.EmitterSpawnRateScale=1`** para não ocultar telegraphs ou efeitos de combate.
- **Paralelismo de CPU para animações (ideal também para multi-core como Xeon E5-2699 v3):** habilita `a.ParallelAnimEvaluation=1`, `a.ParallelAnimUpdate=1`, `a.ParallelAnimInterpolation=1` e `a.ParallelAnimCompletion=1`, combinado ao orçamento dinâmico de animação (`2,5–7 ms`, `MaxTickRate=25`, `MaxInterpolatedComponents=80`) e à fila paralela de visibilidade (`r.ParallelInitViews=1`).
- **Corte cirúrgico do que derruba FPS em multidões:** zera rigs secundários de outros jogadores (`ControlRigBody/Cape/Pants/Weapon=false`, `PetSpawn.Count=0`, `IK.Count=0`, `MeshCollision.Count=0`, `Flux.Count=0`, `LightMovement.Count=0`, `g.Ragdoll.Enable=false`), desativa sombras/VSM, Lumen, DFAO, nuvens, neblina volumétrica, refração, DoF e grama (`grass.DensityScale=0.0`, `foliage.DensityScale=0.5`).
- **Texturas nítidas, PSO fix e baixa latência:** corrige cache PSO e streaming (`MipBias=0`, `MaxAnisotropy=16`, pool dinâmico até `6144 MB`), aplica `t.Streamline.Reflex.Mode=1`, `r.OneFrameThreadLag=0`, `r.VSync=0` e `bSmoothFrameRate=False`.
- **Comportamento ao aplicar:** pede confirmação para atualizar os 3 arquivos com backup automático e **desmarca `T` (Distance View Low)** para não conflitar com a visão `10x`. Ao sair de `W`, restaurar (`R`) ou desinstalar (`U`), os overrides complementares são revertidos com segurança.

---

## Guia das variantes (`TSR`/`TAA`, sombras, nuvens e Lumen)

Nos perfis clássicos (`1` a `5`), você pode ver subpastas para combinar exatamente o visual e o desempenho desejados:

- **`TSR (Recommended)`:** ativa `r.TemporalAA.Upsampling=1`, `r.Tonemapper.Sharpen=1.0` e `r.TSR.Resurrection.*`. Entrega a maior nitidez possível e elimina arrastos do TAA antigo.
- **`TAA`:** usa `r.TemporalAA.Upsampling=0`, `r.Tonemapper.Sharpen=0.5` e `r.TemporalAACurrentFrameWeight=0.35`. Recomendado se você achar a imagem muito nítida ou com serrilhado em movimento.
- **`Astral Shadows`:** zera raios e amostras SMRT (`RayCountDirectional=0`, `RayCountLocal=0`, `SamplesPerRayLocal=0`), gerando sombras mais duras/nítidas exclusivas do mod.
- **`Default Shadows`:** mantém 8 raios SMRT direcionais/locais e 4 amostras locais por raio. Use se `Astral Shadows` deixar sombras pixeladas ou com artefatos.
- **`Astral Clouds`:** aplica `r.VolumetricCloud=0`, `r.VolumetricCloud.ShadowMap=0`, `r.VolumetricFog=0` e `r.VolumetricRenderTarget=0` (grande ganho de FPS em placas antigas ou intermediárias).
- **`Volumetric Clouds`:** omite os cortes acima, mantendo as nuvens e neblina volumétricas padrão do jogo.
- **`Lumen ON` / `Lumen OFF`:** liga ou desliga iluminação global e reflexos Lumen nos perfis `3` e `4`.

### Se algo não ficar bom (dicas rápidas)

- **Nítido demais / prefere suavidade padrão:** mude o Upscaler no jogo para **TAA** (ou escolha a variante `TAA`). Se continuar nítido demais, coloque **Post-Processing Quality: VeryLow** no jogo.
- **Sombras nítidas ou pixeladas demais:** troque para a variante **Default Shadows**.
- **Quer as nuvens padrão de volta:** troque para a variante **Volumetric Clouds**.
- **Perdeu FPS nos perfis `4`/`5`/`7`:** teste **Normal (`3`)**, **Tier 2 (`0`)** ou **Mass PvP (`W`)** conforme o seu uso.
- **Configurações recomendadas no menu do jogo (página do mod):** `Resolution Scale: Native`, `Effect Quality: VeryLow–Low`, `Shadow Quality: VeryLow–Normal`, `Shading Quality: VeryLow–Low`, `Post-Processing Quality: VeryLow` (`Low` para mais nitidez), e para sensibilidade à luz use **Accessibility → Visual Assist → White Point Reduction**.
- **Compilação prévia de shaders ([SCSKiller](https://github.com/BlueHeisenberg/SCSKiller)):** utilitário externo gratuito para pré-compilar shaders antes de abrir o jogo (baixe apenas pelas Releases oficiais e use com o jogo fechado). **Nunca ative o gravador (recorder) dele no AION 2:** ele grava `d3d12.dll` na pasta do jogo, e o próprio projeto avisa sobre risco de bloqueio/ban por anti-cheat.

---

## Opções extras (`Opções [F1]`)

As opções abaixo são opcionais (desligadas por padrão) e funcionam **fora dos perfis** (sozinhas no `Engine.ini` original) ou combinadas sobre o perfil instalado. Marcar/desmarcar na aba **Opções [F1]** recompõe automaticamente o `Engine.ini` a partir do backup original + perfil + extras marcados:

| Tecla | Origem / Função | Observação |
|---|---|---|
| `A` | [Additions.txt](Additions.txt) — *lighting* | Melhoria de iluminação (desmarcada automaticamente ao instalar perfil `7`) |
| `L` | [Additions.txt](Additions.txt) — *latency* | Ajustes gerais para redução de latência |
| `G` | [FSR Frame Generation.txt](FSR%20Frame%20Generation.txt) | Ativa `r.FidelityFX.FI.Enabled=1` com composição síncrona; **bloqueada** com perfil `7`, `[DL]` ou camada DLSS ativa (use só 1 gerador por vez) |
| `F` | [FSR, DLSS, XESS.txt](FSR,%20DLSS,%20XESS.txt) | Base conservadora de estabilidade para FSR; mantém padrões do jogo para DLSS/XeSS |
| `DL` | [Ultra Realistic DLSS 310.6.txt](Ultra%20Realistic%20DLSS%20310.6.txt) | Atalho direto fora dos perfis para **Ultra Realistic DLSS (310.6)**: Quality (`66,67%`), Modelo `M` (`13`), FG 3x (`Frames=2`), Reflex ON, VSync OFF e `bAllowOTAUpdate=True`; bloqueada junto de `G` |
| `S` | [Reduce Stutters.txt](Reduce%20Stutters.txt) | PSO conservador: apenas precaching de PSO/componentes e shader cache, sem corte de partículas ou logs |
| `@C` | [UE5.3 Cine.txt](UE5.3%20Cine.txt) | **`@Cine` da UE 5.3** fora dos perfis: aplica Lumen Cinematic, VSM 8/8, Nanite, SSS Burley, `MaterialQualityLevel=4`, `HairStrands.DeepShadow=1`, AIS 1024 px, FluidFlux, vegetação/grama e nuvens `@Cine` sobre as 4 seções principais **sem** substituir upscaler/DLSS |
| `CPU` | [CPU Extreme Mass Vision.txt](CPU%20Extreme%20Mass%20Vision.txt) | **Redução extrema de CPU + Visão/Mass Combat no máximo** (ideal para Xeon E5-2699 v3 e CPUs com clock baixo): baseado nos INIs reais do cliente AION 2 (`ServerVisible.Length=6000`, `MeshVisible.Count=140`, `NormalNPC.Count=-1`, `ViewDistanceScale=10.0`, `EmitterSpawnRateScale=1`) enquanto corta rigs, pets, IK, física de colisão/dano/ragdoll, `g.char.LightOnPlayer=false`, sombras por personagem, orçamento de animação (`1,5–4 ms` + `URO=1` + `a.ParallelAnim*=1`), `fx.Budget=1 ms` e `MaxSubsteps=2` |
| `H` | [Lumen Performance.txt](Lumen%20Performance.txt) | Lumen econômico (desliga Detail Traces, reduz densidade de probes e reflexos para downsample 2) |
| `J` | [Foliage Reflections.txt](Foliage%20Reflections.txt) | Zera limite de roughness em reflexos dedicados da vegetação |
| `K` | [Crowd Shadows.txt](Crowd%20Shadows.txt) | Retira geometria não Nanite das *coarse pages* de sombra (pode reduzir sombras na neblina) |
| `TX` | [Sharp Textures.txt](Sharp%20Textures.txt) | Texturas mais nítidas: filtro anisotrópico 16x (`r.MaxAnisotropy`, `r.VT.MaxAnisotropy`) e sem viés de mip. Não mexe no pool de memória de texturas |
| `D5` | [DLSS 5 Live.txt](DLSS%205%20Live.txt) | Lado do jogo do [DLSS 5 ao vivo](#dlss-5-ao-vivo): limita o jogo a 60 quadros renderizados por segundo (`t.MaxFPS=60`) e desliga borrão de movimento, granulação e franja de cor, para sobrar GPU para o modelo e diminuir rastros. Em monitor acima de 60 Hz, suba o `t.MaxFPS` no arquivo |
| `O` | [Extended Distance.txt](Extended%20Distance.txt) | Força `r.ViewDistanceScale=10` (alto custo de CPU/GPU; `T` tem prioridade se ambos estiverem ligados) |
| `T` | [Distance View Low.txt](Distance%20View%20Low.txt) | Reduz alcance de players, mobs, objetos, vegetação, luzes e decalques (**pode ocultar indicadores de combate**; vence `O`) |
| `N` | Sem arquivo (interna) | **Memória pelo jogo/original:** remove overrides de pools/streaming dos perfis e devolve controle ao backup original |
| `X` | [Experimental.txt](Experimental.txt) | Menos travadas e nitidez extra (`CreateShadersOnLoad=1`, `KeepLowLevel=1`, `gc=120s`, `MaxAnisotropy=16`) — use com 8 GB+ VRAM |
| `Y` | [Experimental UE5.txt](Experimental%20UE5.txt) | Teste A/B UE 5.3: `r.PSOPrecache.Resources=1`, `r.Lumen.AsyncCompute=1`, `r.Lumen.Reflections.RadianceCache=1` |
| `Z` | [Experimental Shader Compile.txt](Experimental%20Shader%20Compile.txt) | Pré-compilação / lotes agressivos de PSO e threads em `[SystemSettings]` (pode elevar CPU, RAM e tempo de carga) |
| `M` | [Experimental Movement.txt](Experimental%20Movement.txt) | Movimentação / latência / desativa smoothing/acessibilidade de teclado da aplicação (somente chaves reais da UE 5.3) |

### Detalhes e compatibilidade dos extras

- **Compatibilidade em combate:** a antiga opção `E` foi removida porque zerar emissores globalmente pode esconder telegraphs/ataques de chefes (ex.: relatos da comunidade no Ludra). Caso atualize de uma versão antiga, reaplique o perfil ou use `U` para regenerar o `Engine.ini` limpo — atualizar apenas o `.exe` não altera um `.ini` já gravado.
- **`@C` ([UE5.3 Cine.txt](UE5.3%20Cine.txt)):** aplica as configurações `@Cine` da UE 5.3 diretamente no `Engine.ini` sem exigir o perfil `7` e sem editar `GameUserSettings.ini`/`Scalability.ini`. Como vem antes de `H`, `J`, `K`, `O` e `T`, você pode combiná-lo com economia de Lumen (`H`) ou distância `10x` (`O`) sem perder o ajuste fino; também funciona junto de **`DL` (`Ultra Realistic DLSS 310.6`)** ou qualquer outra escolha de upscaler.
- **`CPU` ([CPU Extreme Mass Vision.txt](CPU%20Extreme%20Mass%20Vision.txt)):** pensado especificamente para gargalo de CPU (como Xeon E5-2699 v3 18c/36t e processadores mais antigos) em cidades e PvP massivo. Mantém visibilidade máxima de players e mobs (`ServerVisible.Length=6000`, `NormalNPC.Count=-1`, `r.ViewDistanceScale=10.0`, `r.EmitterSpawnRateScale=1`) enquanto remove desperdício de GameThread/RenderThread (`a.Budget.MaxDynamicBudgetInMs=4.0`, `a.URO.Enable=1`, paralelismo de animação/visibilidade/sombras, `g.char.LightOnPlayer=false`, `BonePhysicalHitEnable=0`, `MaxSubsteps=2`). Mantenha **`[X]`** e **`[M]`** desmarcados ao usar `[CPU]`.
- **`S` (PSO conservador):** não corta partículas, não força pools e não suprime logs; funciona como reforço conservador caso ainda use perfis clássicos `1`–`6`.
- **`Y` ([Experimental UE5.txt](Experimental%20UE5.txt)):** compare com e sem `Y` na mesma rota/batalha medindo 1% lows e uso de RAM; em algumas cenas `AsyncCompute` e `PSOPrecache.Resources` podem aumentar tempo de carregamento ou piorar frametime.
- **`Z` ([Experimental Shader Compile.txt](Experimental%20Shader%20Compile.txt)):** aplicado sempre após `S`, `X` e `Y` em `[SystemSettings]`. Substitui valores dessas chaves apenas nessa seção; para testar `Z` isolado, desmarque `S`, `X` e `Y`.
- **`M` ([Experimental Movement.txt](Experimental%20Movement.txt)):** aplicado por último nas seções `[SystemSettings]`, `[/Script/Engine.Engine]`, `[/Script/Engine.InputSettings]` e `[WindowsApplication.Accessibility]` (não edita o Registro do Windows). A antiga opção `V` e `r.VSync=0` foram retiradas de `M` para respeitar sua escolha de VSync.

### FSR, DLSS, XeSS e Frame Generation (`F` e `G`)

**Não existe uma configuração mágica que maximize FPS e qualidade ao mesmo tempo.** Comece em **Quality** no menu do jogo; use Balanced/Performance se precisar de mais FPS (DLAA/Native AA renderizam em resolução nativa).

| Tecnologia em `F` | Escolha do [arquivo atual](FSR,%20DLSS,%20XESS.txt) |
|---|---|
| **FSR** | Não fixa `QualityMode=0` (Native AA). Mantém vetores de movimento, mip bias e histórico em precisão completa, usando exposição da UE e pesos padrão AMD na máscara reativa/DeDither |
| **DLSS** | Não força preset `K` em todos os modos nem flags sem validação; deixa qualidade e modelo sob controle do jogo ou da aba **DLSS [F2]** |
| **XeSS** | Retira overrides forçados (`Quality=6`, `Supported=1`, PreExposure); um INI não cria suporte XeSS se ausente na build |

- **`G` ([FSR Frame Generation.txt](FSR%20Frame%20Generation.txt)):** ativa `r.FidelityFX.FI.Enabled=1` com `AllowAsyncWorkloads=0` (execução síncrona para evitar artefatos no HUD). Desligue DLSS/XeSS Frame Generation dentro do jogo e reinicie antes de ligar `G`. Não trocamos DLLs nem injetamos arquivos.

Fontes oficiais: [AMD FSR UE Plugin](https://gpuopen.com/learn/ue-fsr/) · [NVIDIA DLSS Unreal](https://developer.nvidia.com/rtx/dlss) · [NVIDIA Presets](https://developer.nvidia.com/blog/nvidia-dlss-updates-for-super-resolution-and-unreal-engine/) · [Intel XeSS Plugin](https://github.com/GameTechDev/XeSSUnrealPlugin/blob/main/README.md).

---

## DLSS 4.5, DLSS Clássico, FSR, Swapper e Preset Neural DLSS 5 (`DLSS / DLSS 4.5 / FSR [F2]`)

No AION 2 (Unreal Engine 5.3), confira em **F2 → DLSS 5 Neural** as versões locais de `AION2.exe`, Streamline, DLSS SR e SL NR. O Astral consulta o perfil NVIDIA pelo caminho do executável e, se não o localizar, pelo nome `aion2.exe`. Se os valores gravados divergirem do pedido, tenta reverter o perfil. **F3** consulta os módulos carregados pelo cliente aberto. Uma DLL instalada, em cache ou carregada não comprova qual modelo foi executado.

**Catálogo de DLLs:** [SHA256SUMS](dlss_cache/SHA256SUMS) registra 15 versões de SR, 15 de RR, 16 de FG e uma de Neural Rendering. Para verificar uma cópia completa, execute `sha256sum -c dlss_cache/SHA256SUMS` na raiz do projeto pelo WSL. O catálogo não instala DLLs nem verifica o executável do aplicativo. Um cache parcial terá arquivos ausentes.

**Como conferir o DLSS durante o jogo**

1. Com o AION 2 aberto, pressione `Alt+Z` e escolha **Estatísticas → Visualização de estatísticas → DLSS** no [NVIDIA App](https://www.nvidia.com/en-us/geforce/news/dlss-4-5-super-resolution-available-now/). Use `Alt+R` para mostrar ou ocultar as estatísticas.
2. Confira o recurso indicado junto ao modelo. SR é Super Resolution, RR é Ray Reconstruction e FG é Frame Generation. Os modelos K, M e L de SR não comprovam DLSS 5 Neural Rendering.
3. A NVIDIA documenta esse painel para verificar modelos de SR. Se não houver indicação explícita de Neural Rendering em execução, trate o DLSS 5 como **Não verificado**, não como desligado. O preset em F2 mostra o pedido feito ao driver. Se F3 não puder consultar os módulos, não desative proteções para tentar obter acesso.

- **Separação por família (`Todos` | `DLSS 4.5` | `DLSS` | `FSR` | `DLSS 5 Neural`):** os botões no topo da aba **`DLSS / DLSS 4.5 / FSR [F2]`** filtram automaticamente os recursos correspondentes:
  - **`DLSS 4.5 → Recomendado (compatibilidade máxima Driver + UE 5.3 + AION 2)`:** configura simultaneamente `[SystemSettings]`, `[ConsoleVariables]` e `[/Script/Engine.RendererSettings]` (seção nativa do AION 2, incluindo `r.NGX.DLSS.DilateMotionVectors=1` e `r.NGX.DLSS.AutoExposure=1`), além de `[/Script/DLSS.DLSSSettings]` (`bEnableDLSSD3D12=True`, `bAllowOTAUpdate=True` e mapeamento por modo `DLAAPreset=K`, `DLSSQualityPreset=K`, `DLSSBalancedPreset=K`, `DLSSPerformancePreset=M`, `DLSSUltraPerformancePreset=L`) e `[/Script/StreamlineRHI.StreamlineSettings]` (`bAllowOTAUpdate=True`). Ao clicar em **`No Driver NVIDIA`**, ativa também `Enable Streamline override` (`0x10E41E06`) junto dos overrides SR/FG no perfil oficial do AION 2 (com rollback transacional e exibição da versão NGX OTA instalada, como **DLSS `310.9.16` / Streamline `2.14.16.0`**), atualizando o runtime sem tocar na pasta do jogo.
  - **`Replace última oficial` (`310.9.16.0+`):** atualiza o manifesto antes da troca e baixa/substitui `nvngx_dlss.dll`, `nvngx_dlssd.dll` e `nvngx_dlssg.dll` pela última versão oficial assinada pela NVIDIA, mantendo DLLs iguais, mais novas ou sem versão identificável e criando backup `.dlsss`. A troca é opcional e exige o jogo fechado.
  - **AION 2 detectado:** os binários nativos ficam em `Aion2\Plugins\DLSS\Binaries\ThirdParty\Win64` e `Aion2\Plugins\StreamlineCore\Binaries\ThirdParty\Win64`; a rota `Pure Native DLSS (Clean Swap / No Hooks)` é suportada. `ReShade`/OptiScaler é tratado como rota intermediária separada, não como requisito para a troca nativa.
  - **`DLSS`:** presets clássicos CNN (`A`–`F`, incluindo `DLSS Clássico (CNN): DLAA` e `Quality`) e perfis gerais do jogo (`PvP`, `Equilíbrio`, `PvE`, `Mass Combat`, `High Astral + Mass`).
  - **`FSR`:** presets **AMD FSR 3.1/4** (`Native AA`, `Quality`, `Balanced`, `Performance`, `Ultra Performance`), **FSR 4 (`r.FidelityFX.FSR4.Enabled=1`)**, **FSR FI 2x** e modo híbrido **FSR Upscaler + DLSS FG `2x–6x`**.
  - **`DLSS 5 Neural` (bloco dedicado `4. Preset neural DLSS 5`):** seletor **separado de Super Resolution (`A`–`M`), Ray Reconstruction e Frame Generation (`A`–`C`)**, voltado exclusivamente ao recurso NGX Feature 18 (`DLSSNR.Hint.Render.Preset` / DRS `0x10E41DF8`, `0x10E41E04`, `0x10E41E05`):
    - **IDs do [driver NVIDIA](https://github.com/NVIDIA/nvapi/blob/main/NvApiDriverSettings.h):** Padrão (`0`), A–D (`1`–`4`) e Mais recente (`0x00FFFFFF`). Esses valores não comprovam o modelo executado, a qualidade ou o desempenho.
    - **Baixar DLL:** se `nvngx_dlssnr.dll` não for encontrada, o bloco 4 oferece o download do [NVIDIA RTX Remix 1.6.1 x64](https://github.com/NVIDIAGameWorks/rtx-remix/releases/tag/remix-1.6.1) (531 MiB). O Astral verifica o SHA-256 do ZIP e da DLL, confere a assinatura NVIDIA e guarda apenas a DLL 310.9.16.0 em `%LOCALAPPDATA%\AstralVision\dlss_cache`. Um arquivo válido é reutilizado. O download não instala o Remix, não altera o jogo e não habilita sozinho o método `No jogo`.
    - **Sem DLSS 5 por troca de DLL:** o **In-Game Replace 4.5+** atualiza só as DLLs que o jogo já usa (`nvngx_dlss.dll`, `nvngx_dlssd.dll` e `nvngx_dlssg.dll`). O cliente do AION 2 não traz a integração de renderização neural do Streamline (`sl.dlss_nr.dll`), por isso o Astral não oferece instalação do DLSS 5 por essa rota.
    - **Remover OptiScaler do jogo:** a v1.0.80 podia instalar o OptiScaler DLSS-NR em `Aion2\Binaries\Win64`. O Astral não instala mais esse componente. Se ele ainda estiver lá, o botão aparece e apaga só o que o manifesto `OptiScaler\astral-install.json` registra, mais o log e as capturas do OptiScaler.
    - **Configuração local:** o Astral só edita um INI existente e reconhecido do [OptiScaler NR 0.2.0-patch1](https://github.com/SmarterGamers/SmarterGamers-DLSS5-Swapper/blob/main/src/core/optiscaler.js) ou [RenoDX 6.5.3](https://github.com/SmarterGamers/SmarterGamers-DLSS5-Swapper/blob/main/src/core/renodx-release.js). Limites conservadores para `nvngx_dlssnr.dll` em Win64: 310.8.0.0 para Padrão/A e 310.9.16.0 para B. Versão ilegível, componentes desconhecidos ou ambíguos bloqueiam a aplicação local. Não instala componentes nem comprova compatibilidade com NCGuard.
    - **Métodos (`No driver`, `No jogo`, `Ambos`):** verifica compatibilidade de jogo, GPU (Blackwell RTX série 50 p/ runtime oficial), driver e componentes detectados (`Não verificado` quando indeterminado). No cliente AION 2 padrão (sem CVar nativa nem componente intermediário `OptiScaler.ini`/`ReShade.ini` + `nvngx_dlssnr.dll`), `No jogo` e `Ambos` ficam **indisponíveis** com explicação técnica (sem simular aplicação), enquanto `No driver` grava e restaura com backup (`Engine.ini.astral-dlss5-neural-backup.json`) sem afirmar ativação em jogo sem comprovação.
- **Sem necessidade de Steam Launch Options:** ao clicar em **`Aplicar INI`**, **`No Driver NVIDIA`** ou **`In-Game Replace 4.5+`**, o Astral Vision grava as CVars diretamente em `[SystemSettings]` **e** `[ConsoleVariables]` do `Engine.ini`, além de `DefaultGraphicsRHI=DefaultGraphicsRHI_DX12` e `s.AsyncLoadingThreadEnabled=True` / `s.EventDrivenLoaderEnabled=True` / `s.UseBackgroundLevelStreaming=True` em `[/Script/Engine.StreamingSettings]` — sem precisar colar `-dpcvars` na Steam.
- **Três modos de aplicação em `[F2]` (usuário escolhe entre Driver NVIDIA ou Replace in-game):**
  1. **`Aplicar INI`:** grava apenas o `Engine.ini` (100% fora da pasta de binários do jogo).
  2. **`No Driver NVIDIA`:** aplica o `Engine.ini` e grava no perfil oficial `aion2.exe` do driver NVIDIA (via `nvapi64.dll` DRS) o modelo de **Super Resolution** e **Frame Generation (`A`/`B`/`C` / Mais recente)** — **sem tocar nas DLLs do jogo e seguro com NCGuard**.
  3. **`In-Game Replace 4.5+` (DLSS Swapper integrado, visível por padrão):** permite definir o **Escopo da troca** (`Upscaler + Frame Generation`, `Somente Upscaler` ou `Somente Frame Generation`), consultar o manifesto oficial `beeradmoore/dlss-swapper` (`Carregar versões`) ou usar **`Replace última oficial`**, validando **MD5** (ZIP e DLL) + **assinatura Authenticode da NVIDIA**, salvando backup **`.dlsss`** (compatível com o DLSS Swapper e restaurável pelo botão **`Restaurar .dlsss`**). **Aviso:** substituir DLLs na pasta do AION 2 pode ser bloqueado ou sinalizado pelo NCGuard (`bb64.dll`); use por sua conta e risco.
- **AMD FSR 4.x Swapper oficial opcional (`fsr_swapper.py`):** ao ativar *Mostrar opções duplicadas / experimentais* em **`Opções [F1]`**, a aba `[F2]` (em `Todos` ou `FSR`) exibe também o atualizador oficial das DLLs `amd_fidelityfx_*_dx12.dll` a partir do repositório oficial `GPUOpen-LibrariesAndSDKs/FidelityFX-SDK` (`v2.4.0` — FSR `4.1.2` / FG `4.0.0`), com validação de **assinatura Authenticode da AMD** e backup **`.fsrbak`**.
- **Camada independente (`[F2]`) ou extra (`[DL]` em `Opções [F1]`):** você pode aplicar `Ultra Realistic DLSS (310.6)` diretamente na aba **Opções [F1]** (`DL`) — inclusive **sem escolher um perfil gráfico** ou combinando com `@C` / `0`–`7` / `R5` / `LI` / `W` — ou escolher qualquer preset/customização na aba **`DLSS / DLSS 4.5 / FSR [F2]`** (ou menu `8` no fallback). Ao ativar, desmarca `G`, desliga geradores concorrentes e solicita Reflex ON (`1`) + VSync OFF.

| Preset (`[F2]`) | Família | Super Resolution | Modelo SR | Frame Generation | Distância |
|---|---|---|---|---|---|
| **PvP / Equilíbrio / PvE** | DLSS | Pelo jogo | NVIDIA App / jogo | OFF / 2x / 4x | Sem override |
| **Mass Combat / High Astral + Mass** | DLSS | Pelo jogo | NVIDIA App / jogo | OFF / até 6x | `2x` / `10x` |
| **DLSS Clássico (CNN) DLAA / Quality** | DLSS | DLAA (`100%`) / Quality (`66,67%`) | `F` / `E` (CNN) | OFF | Sem override |
| **Ultra Realistic DLSS (310.6)** | DLSS 4.5 | Quality (`66,67%`) | `M` (`13`) + `bAllowOTAUpdate=True` | 3x (`Frames=2`) | Sem override |
| **DLSS 4.5 (310.6) DLAA / Quality (K)** | DLSS 4.5 | DLAA (`100%`) / Quality (`66,67%`) | `K` (`11`) + OTA | OFF / 2x (`Frames=1`) | Sem override |
| **DLSS 4.5 (310.6) Balanced / Perf (M)** | DLSS 4.5 | Balanced (`58%`) / Perf (`50%`) | `M` (`13`) + OTA | 2x / 3x | Sem override |
| **DLSS 4.5 (310.6) Ultra Perf (L)** | DLSS 4.5 | Ultra Performance (`33,33%`) | `L` (`12`) + OTA | 4x (`Frames=3`) | Sem override |
| **FSR 3.1/4 Native AA / Quality** | FSR | `100%` / `66,67%` + RCAS + Reactive Mask | AMD FSR | OFF (`FI=0`) | Sem override |
| **FSR 3.1/4 Quality..Ultra + FG 2x** | FSR | `66,67%`..`33,33%` + RCAS + Reactive Mask | AMD FSR | **FSR FI 2x** (`FI=1`, `UIMode=1`) | Sem override |
| **FSR 4 Native AA / Quality / Balanced / Perf** | FSR | `100%`..`50%` + `r.FidelityFX.FSR4.Enabled=1` | AMD FSR 4 (fallback 3.1) | OFF ou **FI 2x** | Sem override |
| **FSR 3.1/4 Quality + DLSS FG 2x–6x** | FSR | `66,67%` + RCAS (`DLSS SR=0`) | AMD FSR (upscaler) | **DLSS FG `2x–6x`** (`Reflex=1`) | Sem override |

> **Nota sobre FSR 4 em GPUs NVIDIA vs Radeon:** o cliente Steam embarca `amd_fidelityfx_upscaler_dx12.dll` `4.0.3.604` (atualizável opcionalmente para `4.1.2` via **AMD FSR 4.x Swapper** em `[F2]`). Em GPUs NVIDIA (como a RTX 5070), o caminho ML do FSR 4 normalmente cai para o fallback analítico FSR 3.1 — em RTX prefira **DLSS 4.5 (`J`/`K`/`L`/`M`)**.

- **Personalização em `DLSS [F2]`:**
  - **Escala:** Pelo jogo, `DLAA / nativo (100%)`, `Quality (66,67%)`, `Balanced (58%)`, `Performance (50%)` ou `Ultra Performance (33,33%)`.
  - **Modelo SR:** `Jogo / NVIDIA App (-1)`, `Automático (0)`, `A`–`N` (`1`–`14`) — sendo **`J` (`10`)**, **`K` (`11`)**, **`L` (`12`)** e **`M` (`13`)** os modelos Transformer atuais (a NVIDIA recomenda `K` para DLAA/Quality/Balanced, `M` para Performance e `L` para Ultra Performance). `A`–`G` são legados/descontinuados e `H`/`I`/`N` são reservados (podem cair para o padrão na DLL).
  - **Frame Generation:** `Desligado` ou `2x` a `6x` (`FramesToGenerate=1..5`; `5x`/`6x` dependem de suporte da GPU/build).
  - **Distância:** `Sem override`, `2x`, `3x`, `5x` ou `10x`.
  - **Reconstrução de raios (`nvngx_dlssd.dll`) e Modelo FG (`A`/`B`/`C`) no Driver NVIDIA:** o NVIDIA App reporta **Reconstrução de raios = Não compatível** no AION 2 (por isso `r.NGX.DLSS.DenoiserMode=1` foi removido dos presets). Já as **predefinições oficiais do driver NVIDIA** para `aion2.exe` — **Super Resolution** (`0x10E41DF3`, `A`–`O` / `Mais recente`) e **Frame Generation** (`0x10E41DF1`, `Predefinição A/B/C` / `Mais recente`) — podem ser lidas e aplicadas diretamente pela aba **`DLSS / DLSS 4.5 / FSR [F2]`** via `nvapi64.dll` (**sem alterar DLLs do jogo e seguro com NCGuard**).
- **Mass Combat no menu do jogo:** ajuste `Mass Combat Quality`, `View Distance` e `Character Quality` no máximo dentro do AION 2; o **Diagnóstico [F3]** apenas lista versões das DLLs `nvngx*`/`sl.*` do processo Steam em execução e pesquisa nomes de chaves de combate nos `.ini`.

### DLSS 5 ao vivo

Opção no bloco 4 da aba **`DLSS / DLSS 4.5 / FSR [F2]`**. Não precisa de OptiScaler nem de outra ferramenta. Não grava nada na pasta do AION 2 e não carrega nada dentro do processo do jogo.

**Como funciona:** o Astral captura a janela do jogo por fora, com a API de captura de tela do Windows (a mesma que o OBS usa), roda o modelo DLSS 5 da NVIDIA (`nvngx_dlssnr.dll`) em cada quadro na GPU e mostra o resultado em uma janela exatamente acima do jogo. Mouse e teclado vão direto para o jogo.

**Como usar**

1. Abra o AION 2 em DirectX 12, em janela ou sem bordas.
2. No Astral, aperte **`Baixar DLL (531 MiB)`** uma vez. A DLL vai só para o cache do Astral.
3. Escolha um preset e aperte **`Ligar DLSS 5 ao vivo`**. O mesmo botão desliga.

| Preset | Modelo e resolução |
|---|---|
| `Ultra desempenho` | modelo B em 33% |
| `Desempenho` (padrão) | modelo B em 50% |
| `Equilibrado` | modelo A em 50% |
| `Qualidade` | modelo A em 75% |
| `Qualidade máxima` | modelo A em 100% |

- O modelo A é o de qualidade e o B é o mais leve. A porcentagem é a resolução em que o modelo roda. Abaixo de 100%, o Astral aplica sobre a imagem original só a mudança que o modelo fez, e o detalhe da imagem continua inteiro.
- Os presets mais baixos gastam menos GPU.
- Ligado por esse botão, deixe o Astral aberto. O efeito também desliga quando o Astral ou a janela do jogo fecham.
- A janela do Astral some e espera quando o jogo é minimizado, perde o foco, fica um segundo sem mandar imagem ou quando a captura vem preta (tela de carregamento, por exemplo).
- O registro de cada sessão fica em `%LOCALAPPDATA%\AstralVision\dlss5_live\dlss5_live.log`.

**Início automático**

O botão **`Ligar sozinho com o AION 2`**, no mesmo bloco, liga o DLSS 5 ao vivo com o preset escolhido toda vez que o jogo abre, e desliga quando ele fecha. Funciona com o Astral fechado.

- Ele registra a tarefa `AstralVisionDlss5Live` no Agendador de Tarefas do Windows. Ela roda no logon, com direitos de administrador, e fica esperando a janela do AION 2.
- O processo usa uma cópia própria do programa, `%LOCALAPPDATA%\AstralVision\AstralVisionDlss5.exe`. O Astral atualiza essa cópia depois de uma atualização.
- **`Desativar início automático`** remove a tarefa e para o processo.
- Enquanto está ativado, o botão manual fica desabilitado. Para trocar de preset, desative e ative de novo.
- **Risco:** o risco de anti-cheat descrito abaixo passa a valer toda vez que o jogo abre, sem você clicar em nada.

Linha de comando equivalente: `AstralVision.exe --dlss5-live --dlss5-preset <ultra_performance|performance|balanced|quality|ultra_quality>`.

**Requisitos:** NVIDIA RTX série 50, Windows 10 2004 ou mais novo (Windows 11 recomendado) e jogo em SDR. HDR não é suportado.

**Custo medido:** milissegundos por quadro na RTX 5070, com imagem de 3840×2160 e a GPU sem jogo rodando.

| Modelo | 100% | 75% | 50% |
|---|---|---|---|
| A (qualidade) | 30 | 12,7 | 6,9 |
| B (mais leve) | 12,5 | 7,7 | 4,5 |

Com o jogo usando a mesma GPU, esse tempo sobe e o FPS do jogo cai. Os presets mais baixos gastam menos GPU. Comece no `Desempenho`.

**Desempenho com o jogo aberto:** no teste dentro do AION 2, o jogo passava de 80 quadros por segundo e a janela do Astral mostrava cerca de 25. O jogo sozinho ocupa 99% da GPU, e o Windows dá tempo de GPU primeiro ao programa em foco. Medido com o jogo rodando, em 3840×2160 na RTX 5070 e monitor de 60 Hz: Equilibrado mostra 31 quadros por segundo, Desempenho 45 e Ultra desempenho 49. A captura do Windows entrega no máximo a taxa do monitor, então 60 é o teto nesse monitor. Pedir prioridade de GPU ao Windows não mudou esses números. O que ajuda: um preset mais leve, limitar o FPS do jogo à taxa do monitor (sobra GPU para o modelo) e acompanhar os quadros do jogo (abaixo). O registro da sessão ganha a cada 5 s uma linha `desempenho:`, com os quadros capturados, do modelo e mostrados por segundo.

**DLSS 4.5 ao vivo:** o seletor de modelo do mesmo bloco troca o DLSS 5 pelo DLSS 4.5 (Super Resolution, `nvngx_dlss.dll` mais novo do cache do Astral), com os modelos K, L ou M. Ele roda em modo DLAA sobre a imagem capturada: sem a profundidade e sem o movimento real do jogo, que só existem dentro dele. As predefinições A, B e C são do DLSS Frame Generation, que só funciona dentro do jogo; para elas use **No Driver NVIDIA**. Com o DLSS 4.5 o preset define só a resolução do modelo.

**Acompanhar os quadros do jogo:** com a caixa **`Acompanhar os quadros do jogo`** marcada (padrão), cada quadro que o jogo mostra vai à tela na hora, somado ao efeito do último quadro que o modelo terminou. A tela acompanha o jogo, inclusive os quadros criados pelo gerador de quadros dele (DLSS ou FSR Frame Generation), e o modelo roda no ritmo que a GPU deixar. Testado dentro do AION 2 em 3840×2160 na RTX 5070 com monitor de 60 Hz: Qualidade máxima mostra cerca de 53 quadros por segundo com o modelo a 6, Equilibrado mostra 60 com o modelo a 21 e Desempenho 60 com o modelo a 29. O efeito do modelo chega atrasado (até um quadro do modelo): onde algo se moveu nesse tempo, o efeito não entra e aparece a imagem do jogo sem tratamento, então personagens em movimento rápido recebem menos efeito nos presets pesados. Com a caixa desmarcada, só os quadros tratados pelo modelo vão à tela.

A captura do Windows entrega no máximo a taxa do monitor: em um monitor de 60 Hz a tela mostra 60 quadros por segundo, mesmo com o jogo a 120.

**Limites**

- A imagem chega com algum atraso (captura mais modelo).
- O jogo não entrega os dados de movimento. O movimento é estimado pela própria imagem, e movimentos rápidos podem deixar rastros.
- A interface do jogo é processada junto com a imagem.
- A imagem passa pela composição do Windows. G-SYNC/VRR pode não acompanhar a janela do Astral.

**O que foi testado:** o motor foi validado na RTX 5070 (driver 621.47) com uma janela de teste. O modelo carregou e processou os quadros, e a janela do Astral acompanhou minimizar, restaurar, desligar e religar. **Dentro do AION 2**, em 3840×2160 na RTX 5070, a captura, o modelo e a janela funcionaram com o NCGuard ativo, em uma sessão de cerca de um minuto. Uma sessão não prova que o NCGuard nunca vai reagir.

**Driver da NVIDIA:** o driver segura em poucos quadros por segundo (20 no PC de teste) os programas que não são donos da janela em foco, e a janela do Astral nunca recebe o foco. Enquanto ela está na tela, o Astral responde ao driver, dentro do próprio processo do Astral, que a janela em foco é a dele. O jogo e o processo dele não são tocados.

**Anti-cheat:** o recurso não toca nos arquivos nem no processo do jogo, e o Astral não esconde a janela de capturas de tela nem do anti-cheat. Mesmo assim, ele captura a janela do jogo e desenha outra por cima, o mesmo tipo de janela que programas de trapaça usam, e o NCGuard pode detectar isso. A NCSOFT não autoriza nem proíbe especificamente este tipo de ferramenta, e não encontramos caso confirmado de punição. Mas a [política de operação](https://www.plaync.com/policy/operation/aion2global) prevê banimento permanente, em todos os jogos da NC, por "programas não autorizados" já na primeira vez, e quem decide o que se enquadra é ela. A própria NC avisa que [programas sobrepostos à tela podem travar o jogo](https://help.plaync.com/faq/aion2global?faqNo=7248). Use por sua conta e risco.

Fontes técnicas: [NVIDIA DLSS SDK Presets](https://github.com/NVIDIA/DLSS/blob/main/include/nvsdk_ngx_defs.h) · [Streamline DLSS](https://github.com/NVIDIA-RTX/Streamline/blob/main/docs/ProgrammingGuideDLSS.md) · [Streamline DLSS-G](https://github.com/NVIDIA-RTX/Streamline/blob/main/docs/ProgrammingGuideDLSS_G.md) · [NVIDIA App Release Highlights](https://www.nvidia.com/pt-br/software/nvidia-app/release-highlights/).

---

## Steam Launch Options (`Dicas [F6]`)

Abra a aba **Dicas [F6] → Steam Launch Options** para selecionar um preset e clicar em **Copiar** (envia direto para a área de transferência) e colar em **Steam > AION 2 > Propriedades > Geral > Opções de inicialização**:

- **Base segura (UE 5.3 DX12):**
  ```text
  -dx12 -nosplash -nothreadtimeout
  ```
- **CPU fraca / poucos núcleos (2–4 cores ou clock baixo):**
  ```text
  -dx12 -nosplash -nothreadtimeout -AsyncLoadingThread -NoVSync
  ```
- **Xeon / muitos núcleos com clock baixo (ex.: Intel Xeon E5-2699 v3, 18c/36t Haswell-EP):**
  ```text
  -dx12 -nosplash -nothreadtimeout -AsyncLoadingThread -foregroundworkers=8
  ```
  Ou testando todos os núcleos (`-USEALLAVAILABLECORES` já é padrão na UE 5.3 Shipping e em 36 threads pode disputar locks; teste `-foregroundworkers=6..12`). Combine com o perfil **`W- Mass PvP Max Vision`** (`a.ParallelAnim*=1`). Fora da Steam, use plano de energia **Alto Desempenho** no Windows e, havendo micro-stutter, teste afinidade em núcleos físicos pares (sem HT) no Gerenciador de Tarefas.
- **Mod original ([Additions.txt](Additions.txt)):**
  ```text
  -xgeshadercompile -nothreadtimeout
  ```

| Parâmetro UE 5.3 | Função e observação em builds Shipping |
|---|---|
| `-dx12` / `-d3d12` | Força RHI DirectX 12 (exclusivo no AION 2: o cliente cozinha apenas `PCD3D_SM6`) |
| `-nothreadtimeout` | Desativa timeout da render thread em travadas longas (algumas builds Shipping ignoram) |
| `-nosplash` | Pula a tela inicial de splash |
| `-AsyncLoadingThread` | Dedica thread separada para carregamento assíncrono de assets (se suportado) |
| `-USEALLAVAILABLECORES` | Solicita todos os núcleos na TaskGraph (já padrão na UE 5.3 Shipping) |
| `-foregroundworkers=N` | Define workers de primeiro plano na TaskGraph |
| `-PreferredProcessor=N` | Núcleo preferencial de afinidade na engine |
| `-NoVSync` / `-NoVerifyGC` | Força `r.vsync=0` na inicialização / pula checagens de GC |
| `-xgeshadercompile` | Flag de build distribuída XGE herdada do mod; geralmente ignorada em Shipping |

**Evite flags inexistentes, incompatíveis ou arriscadas com anti-cheat:** `-dx11`/`-d3d11` (`DefaultEngine.ini` do AION 2 remove `PCD3D_SM5`), `-high` (Source Engine), `-malloc=system`/`-malloc=mimalloc`, `-availablecores`/`-workerthreads`/`-maxthreads`, `-onethread`/`-norhithread` e wrappers `cmd /c start /high %command%` (risco com NCGuard).

---

## Distance View Low (`T`) e Experimental (`X`)

- **`T` ([Distance View Low.txt](Distance%20View%20Low.txt)):** reduz alcance e detalhe de players, mobs, objetos, vegetação, terreno, sombras, luzes e decalques (pode ocultar áreas de perigo em combate; tem precedência sobre `O`).
- **`X` ([Experimental.txt](Experimental.txt)):** troca mais RAM/VRAM por menos travadas e nitidez em GPUs com 8 GB+ VRAM:

| Chave | Efeito |
|---|---|
| `r.CreateShadersOnLoad=1` | Cria shaders ao carregar, reduzindo compilação em tempo de jogo (usa mais memória) |
| `D3D12.PSOPrecache.KeepLowLevel=1` | Mantém PSOs pré-compilados do D3D12 em memória ([PSO precaching](https://dev.epicgames.com/documentation/unreal-engine/pso-precaching-for-unreal-engine)) |
| `gc.TimeBetweenPurgingPendingKillObjects=120` | Aumenta intervalo do garbage collector de 61,1 s para 120 s (menos picos, mais RAM retida) |
| `r.MaxAnisotropy=16` | Filtro anisotrópico 16x com baixo impacto na GPU |

---

## Memória da GPU e tecla `N`

Exceto nos perfis **`0- PerfMod`** e **`W- Mass PvP Max Vision`** (que já gerenciam seus próprios pools dinâmicos por porcentagem de VRAM), o instalador lê a memória dedicada da GPU principal via DXGI e ajusta `r.Streaming.PoolSize`, `r.Streaming.MaxTempMemoryAllowed`, `r.Nanite.Streaming.StreamingPoolSize` (limitados à soma de 50% da VRAM) e `[TextureStreaming] PoolSizeVRAMPercentage=50`:

| VRAM detectada | Pool de texturas | Memória temporária | Pool Nanite |
|---|---|---|---|
| 15 GB ou mais | 3072 MB | 384 MB | 256 MB |
| 11 a 15 GB | 2048 MB | 256 MB | 256 MB |
| 7 a 11 GB | 1750 MB | 224 MB | 256 MB |
| 5 a 7 GB | 1300 MB | 160 MB | 192 MB |
| 3 a 5 GB | 900 MB | 128 MB | 128 MB |
| menos de 3 GB | 700 MB | 128 MB | 128 MB (limitado a 50%) |

- **Tecla `N` (Memória pelo jogo / original):** remove os overrides de pool/streaming dos perfis e do instalador, restaurando os valores do primeiro backup original (inclusive em `[TextureStreaming]`). Não desativa os ajustes de compilação/GC de `X` ou `Z`.

---

## Backups, somente leitura e outros `.ini`

Todos os arquivos de configuração do jogo ficam em `%LOCALAPPDATA%\AION2\Saved_Steam\Config\Windows`:

| Arquivo | Função |
|---|---|
| `Engine.ini` | Configuração ativa carregada pelo AION 2 |
| `Engine.ini.original.bak` | Cópia do arquivo original feita na primeira execução (base de cada instalação) |
| `Engine.ini.backup-*` | Backups manuais (`B`) e automáticos (`-auto`) quando o arquivo muda fora do instalador. Backups `-live` vêm da antiga aba Live e continuam restauráveis em `F5` |
| `Engine.ini.astralvision.json` | Estado atual (perfil, opções extras, camada DLSS, assinatura e upscaler capturado) |
| `Engine.ini.astral-dlss5-neural-backup.json` | Backup do estado anterior ao aplicar/restaurar o bloco `DLSS 5 Neural` (`[F2]`) |
| `GameUserSettings.ini` / `Scalability.ini` | Configurações complementares aplicadas pelos perfis **`7`**, **`R5`**, **`LI`** e **`W`** |
| `*.astral-ultra-backup-*` | Backups dos INIs complementares salvos antes de aplicar `7`, `R5`, `LI` ou `W` |
| `Engine.ini.astral-ultra.json` / `*.pending.json` | Registro de overrides e diário de recuperação atômica (não editar) |
| `.astralvision.lock` | Bloqueio do sistema operacional por pasta para evitar gravações simultâneas |

- **Preservação de upscaler do jogo:** alterações de ativação/qualidade/escala em `[/Script/Engine.RendererSettings]` feitas dentro do jogo são capturadas automaticamente na próxima aplicação.
- **Somente leitura (`P`):** impede o jogo de sobrescrever o `Engine.ini`; caso precise mudar upscaler ou Frame Generation pelo menu do jogo, desmarque `P`, altere no jogo, feche o jogo e marque novamente.
- **Outros INIs (`Avançado [F4]`):** lista arquivos `.ini` reais na mesma pasta do `Engine.ini` (sem subpastas ou symlinks), permite editar chaves escalares existentes preservando codificação/quebras de linha e cria backups individuais (`<arquivo>.astral-backup-*`).

---

## Assinatura digital

Cada release oficial é compilada no GitHub Actions e assinada com o mesmo certificado autoassinado fixo (`CN=Astral Vision - Release`, thumbprint `C9DED1BED29518F899115B0DB13A5FE46A25DDEA`) e carimbo de tempo oficial da DigiCert (`http://timestamp.digicert.com`).

O certificado público vai embutido no `.exe`, enquanto a chave privada permanece isolada nos Secrets do repositório (`SIGNING_PFX_BASE64`). Ao instalar uma única vez no usuário atual (pelo diálogo inicial ou pela aba **Segurança**), o Windows reconhece todas as releases oficiais sem alertas do SmartScreen.

---

## Linha de comando, Python e compilação

```text
AstralVision.exe [--ini CAMINHO\Engine.ini] [--profiles PASTA]
AstralVision.exe --check-update | --update
AstralVision.exe --focus-boost | --install-focus-boost | --uninstall-focus-boost
AstralVision.exe --win-check | --win-apply [--keep-hvci] [--keep-mitigations] | --win-revert
AstralVision.exe --dlss5-live --dlss5-preset <ultra_performance|performance|balanced|quality|ultra_quality>
```

- `--check-update` consulta a versão oficial mais recente. `--update` baixa, verifica e aplica a atualização.
- `--focus-boost`: monitora o foco do `AION2.exe` (sem abrir/injetar no processo) e aplica o plano de maior energia do Windows + energia máxima da GPU NVIDIA (via NVAPI) somente enquanto o jogo estiver em foco, restaurando tudo ao sair do foco ou encerrar. `--install-focus-boost` / `--uninstall-focus-boost` instalam ou removem o monitor no Startup do Windows.
- `--win-check` / `--win-apply` / `--win-revert`: diagnóstico e otimizações reversíveis do Windows (também disponíveis no script avulso [scripts/Optimize-Windows-LowIPC.ps1](scripts/Optimize-Windows-LowIPC.ps1) e integradas na aba **Windows [F7]** / item **`WIN`**).
- `--dlss5-live`: processo de segundo plano do [DLSS 5 ao vivo](#dlss-5-ao-vivo). Espera a janela do AION 2, liga o efeito com o preset de `--dlss5-preset` (e acompanhando os quadros do jogo com `--dlss5-fg`) e desliga quando o jogo fecha.
- Pastas de perfil (`0-` a `7-`, `PT-`, `W-`, `LI-` e `R5-`) colocadas ao lado do executável têm prioridade sobre as embutidas no `.exe`.
- Para rodar pelo código-fonte em Python (com a interface Textual listada em [requirements.txt](requirements.txt)):
  ```powershell
  pip install -r requirements.txt
  python astral_vision.py
  ```

### Compilar o executável

Requisitos: Windows, Python 3.14, Windows PowerShell 5.1+ (ou PowerShell 7 `pwsh`) e Visual Studio Build Tools com C++ (MSVC). Execute no diretório do repositório:

```powershell
./build.ps1
```

O [build.ps1](build.ps1) compila o motor nativo ([engine/astral_dlss5.cpp](engine/astral_dlss5.cpp)) com MSVC por meio de [engine/build.ps1](engine/build.ps1), gera o executável único com Nuitka `--mode=onefile`, assina com certificado local e carimbo DigiCert e deixa `AstralVision.exe` na raiz do projeto. O [workflow de release](.github/workflows/release.yml) testa, assina o executável com o certificado oficial e publica o `AstralVision.exe` a cada push em `main`.

---

## Avisos

- Os perfis `1`–`5` e as opções base são originários do mod [Astral Vision](https://www.nexusmods.com/aion2/mods/3), de seu respectivo autor. Os presets `0- PerfMod`, `6- Clear Visuals`, `7- Ultra Realistic`, `R5- RTX 5070 Ultra Smooth`, `LI- CPU Low IPC Tunning`, `PT- Potato Mode` (baseado em [r/Aion2](https://www.reddit.com/r/Aion2/comments/1p3sac3/potato_mode_graphics/)), `W- Mass PvP Max Vision`, a aba `DLSS / DLSS 4.5 / FSR [F2]` (com integração NVAPI DRS e DLSS/FSR Swapper), o otimizador Windows `[F7]`, a atualização OTA do executável, a interface Textual e os extras (`DL`, `@C`, `CPU`, `Y`, `Z`, `M`) são integrações/adições deste projeto.
- Este projeto não é oficial nem afiliado à NCSOFT. Modificações em arquivos de configuração dependem do suporte da build atual do cliente e políticas do anti-cheat (NCGuard): use por sua conta e risco.
- O **DLSS 5 ao vivo** captura a janela do jogo e desenha outra por cima. O NCGuard pode detectar isso, e a NCSOFT prevê banimento permanente por "programas não autorizados". Funcionou em uma sessão curta dentro do AION 2, o que não prova que o NCGuard nunca vai reagir. Com o início automático, esse risco vale toda vez que o jogo abre, sem clique. Use por sua conta e risco.
