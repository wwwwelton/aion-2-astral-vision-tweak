# AION 2 Astral Vision Tweak

Instalador de terminal para aplicar os perfis do mod [Astral Vision](https://www.nexusmods.com/aion2/mods/3) no **AION 2 Global da Steam**. Grava perfis e opções no `Engine.ini`, oferece perfis DLSS experimentais e permite editar outros `.ini` da mesma pasta com backups independentes.

## Baixar

**[Baixar o AstralVision.exe](https://github.com/wwwwelton/aion-2-astral-vision-tweak/releases/latest/download/AstralVision.exe)** (versão mais recente)

As versões anteriores estão em [Releases](https://github.com/wwwwelton/aion-2-astral-vision-tweak/releases). Não é preciso instalar Python nem baixar os perfis: tudo já está dentro do `.exe`.

## Como usar

1. **Feche o jogo.** Com o `AION2.exe` aberto, o programa bloqueia alterações nos `.ini`; o diagnóstico continua disponível.
2. Abra o `AstralVision.exe`. Se o SmartScreen avisar, clique em **Mais informações** e depois em **Executar assim mesmo**. O aviso aparece porque o `.exe` usa um certificado autoassinado, sem reputação no Windows.
3. Na primeira execução, com o jogo fechado, o programa cria o `Engine.ini.original.bak` e pergunta sobre o certificado. Criar esse backup original também exige o jogo fechado. Veja [Assinatura](#assinatura) antes de responder; se preferir, escolha **Agora não**, pois o programa funciona do mesmo jeito.
4. Pressione uma tecla de `1` a `7` para instalar um perfil e escolha a variante, quando houver. Só um perfil fica instalado por vez: instalar outro substitui o atual.
5. Marque as opções extras que quiser e abra o jogo pela Steam.

Use as setas e Enter, ou as teclas abaixo:

| Tecla | Ação |
|---|---|
| `1` a `7` | Instala um perfil. Na tecla do perfil já instalado, troca a variante (ou reinstala, nos perfis 6 e 7) ou desinstala |
| `8` | Perfis DLSS experimentais do documento e seletores de modelo, escala, geração de quadros e distância |
| `9` | Consulta DLLs do jogo Steam aberto ou busca chaves de combate nos `.ini`, sem alterar arquivos |
| `A` `L` | Additions: melhorar iluminação e reduzir latência |
| `G` | FSR Frame Generation; não liga outro upscaler; use só um gerador por vez |
| `F` | Base de estabilidade FSR; DLSS/XeSS mantêm os padrões e a qualidade do jogo |
| `S` | PSO conservador: sem cortes de partículas, pools fixos ou supressão de logs |
| `H` | Lumen econômico: menos precisão de iluminação e reflexos |
| `J` | Reflexos econômicos na vegetação |
| `K` | Reduz sombras não Nanite na neblina; teste em cenas densas |
| `O` | Distância extrema 10x; alto custo de CPU/GPU e streaming |
| `T` | Distance View Low: menos distância e detalhe; vence `O` e pode afetar indicadores de combate |
| `N` | Memória pelo jogo/backup original: retira overrides de pools e streaming dos perfis |
| `X` | Experimental: menos travadas e texturas mais nítidas, usando mais memória |
| `Y` | Experimental UE 5.3: PSO de recursos e Lumen assíncrono; teste opcional, pode piorar desempenho |
| `Z` | Experimental: Shader Compile / PSO; pode aumentar CPU, RAM e tempo de carregamento |
| `M` | Experimental: Movimentação / Latência; ajustes de cast não verificados, altera suavização e acessibilidade |
| `P` | Marca ou desmarca o `Engine.ini` como somente leitura |
| `U` | Desinstala tudo e restaura o `Engine.ini` original |
| `B` / `R` | Cria um backup / restaura um backup |
| `I` | Edita uma chave existente ou restaura backups de outros `.ini` da mesma pasta |
| `C` | Assinatura e certificado do `.exe` |
| `D` | Dicas do mod |
| `Q` | Sair |

### Perfis

| Perfil | Resumo |
|---|---|
| 0. PerfMod | 4 tiers prontos (`new_profiles`): MaxPerf, Balanced Sharp, Ultra 8GB VRAM e BudgetFix |
| 1. Very Low | Denoisers e SSR desativados |
| 2. Default | Sombras e reflexos estáveis |
| 3. Normal | Mais sombras e AO melhor; Sharp Shadows do Astral Vision e Volumetric Clouds opcionais |
| 4. High | Nanite ativado contra pop-in em GPUs modernas; reduz o desempenho em placas antigas |
| 5. Very High | Lumen e Nanite ativados; cabelo e sombras de contato seguem a configuração do jogo |
| 6. Clear Visuals | Remove profundidade de campo, granulação, aberração cromática e motion blur, com os mesmos ajustes de memória dos demais perfis |
| 7. Ultra Realistic | Lumen Cinematic, reflexos translúcidos, sombras 8/8, vegetação densa, TSR + FG 3x e INIs complementares; alto custo |
| W. Mass PvP Max Vision | UE 5.3 + AION 2: visão 10x e players no máximo (sem cap `MeshVisible`), PSO cache fix e cortes de rigs/sombras/Lumen para rodar liso em PvP massivo |

Nos perfis 2–5, as variantes com sombras padrão usam até oito raios SMRT e quatro amostras locais em vez de 22; as variantes Astral mantêm seus valores próprios. O perfil 5 também deixa o jogo controlar cabelo e sombras de contato e amplia o limite de roughness dos reflexos Lumen para 0,4. Isso pode melhorar detalhes ou reduzir custo de sombras, mas também pode aumentar o custo de cabelo, sombras de contato e reflexos. A eficácia depende da build do jogo e não foi medida.

O menu **Dicas** traz as variantes, as configurações recomendadas no jogo, o que fazer se a imagem ficar nítida demais ou você perder FPS, e o link do [SCSKiller](https://github.com/BlueHeisenberg/SCSKiller), que compila os shaders antes de jogar e deixa o jogo mais fluido. Se usá-lo, não ative o gravador dele no AION 2: ele coloca uma DLL na pasta do jogo, e o próprio SCSKiller avisa que isso pode dar ban em jogos com anti-cheat.

### PerfMod (`0`) e Mass PvP Max Vision (`W`)

- **`0. PerfMod`:** integra os quatro presets da pasta `new_profiles` ([Tier 1 MaxPerf](0-%20PerfMod/Tier%201%20-%20MaxPerf/Engine.ini), [Tier 2 Balanced Sharp](0-%20PerfMod/Tier%202%20-%20Balanced%20Sharp/Engine.ini), [Tier 3 Ultra 8GB VRAM](0-%20PerfMod/Tier%203%20-%20Ultra%20%288GB%20VRAM%29/Engine.ini) e [Tier 3 Ultra BudgetFix](0-%20PerfMod/Tier%203%20-%20Ultra%20%28BudgetFix%29/Engine.ini)), mantendo suas seções `[/Script/Engine.RendererSettings]`, `[/Script/Engine.StreamingSettings]` e `[SystemSettings]` (PSO cache fix, streaming de texturas, orçamentos dinâmicos de memória e `g.OptimizeChar.*`) sem sobrescrever `r.Streaming.PoolSize=-1`.
- **`W. Mass PvP Max Vision`:** perfil dedicado a **PvP massivo liso com visão máxima e players no máximo**. Combina o fix de PSO/streaming da UE 5.3 com `r.ViewDistanceScale=10.0`, `r.SkeletalMeshLODRadiusScale=2.0`, `wp.Runtime.LoadingRangeRatio=1.25`, sem limite de `g.OptimizeChar.MeshVisible.Count`, mantendo `r.EmitterSpawnRateScale=1` e cortando ControlRig/pets/IK/ragdoll secundários, sombras pesadas, Lumen e nuvens. Também aplica [GameUserSettings.ini](W-%20Mass%20PvP%20Max%20Vision/GameUserSettings.ini) (`sg.ViewDistanceQuality=4`, `sg.ModelQuality=3`, grupos de sombra/GI/nuvem em `0`) e [Scalability.ini](W-%20Mass%20PvP%20Max%20Vision/Scalability.ini) com backup e restauração automática ao sair.

### Ultra Realistic: qualidade alta com distância extrema opcional

O [Engine.ini do perfil 7](7-%20Ultra%20Realistic/Engine.ini) é independente dos perfis antigos. Não herda seus cortes de cabelo, nuvens, reflexos ou filtros temporais. “Ultra Realistic” é o nome do preset, não uma conversão dos assets nem garantia de realismo fotográfico.

- **Distância/vegetação:** `r.ViewDistanceScale=2`, densidade de vegetação e grama completa (`1`), LOD de vegetação 4x, alcance de culling de vegetação/grama 3x, `foliage.MinLOD=-1`, `foliage.DitheredLOD=1`, `foliage.MinimumScreenSize=0.00001`, `DiscardDataOnLoad=0` e `grass.DisableDynamicShadows=0` (sombras na grama conforme o asset). `O` permite distância 10x. Não força LOD0 global, não desliga oclusão e não altera limites do servidor ou dos assets.
- **Iluminação/reflexos:** amostragem Cinematic documentada na UE 5.3: downsample 8, resolução de traçado 16 e orçamento de 1000 probes. Mantém reflexos em resolução completa, roughness até 0,4 também na vegetação e habilita reflexos de alta qualidade na primeira camada translúcida. Requer suporte e dados compilados no jogo.
- **Sombras/materiais:** Nanite/VSM em cache, oito raios SMRT e oito amostras por raio; materiais High (`r.MaterialQualityLevel=1`), refração e volume de iluminação translúcida de 64. Não força hardware ray tracing, Path Tracing ou tesselação.
- **Atmosfera:** nuvens e neblina volumétricas ligadas; modo 1 do render target de nuvens melhora resolução sem usar o caminho offline. Exige nuvens, luzes e materiais existentes na cena: um INI não os cria.
- **Texturas/imagem:** anisotropia 16x, mip bias 0, streaming ativo, sharpening reduzido para 0,2, bloom/exposição de qualidade alta, sem aberração cromática, motion blur ou profundidade de campo.
- **TSR + FG 3x:** preserva a escala de resolução definida no jogo e solicita dois quadros gerados via Streamline DLSS-G. O jogo pode não aceitar FG com TSR.

**Além do Engine.ini:** ao aplicar `7`, o instalador mescla os [grupos do GameUserSettings.ini](7-%20Ultra%20Realistic/GameUserSettings.ini) em `[ScalabilityGroups]` no nível 4 (Cinematic), sem tocar em resolução, HDR, áudio, VSync, credenciais ou atalhos. O [Scalability.ini](7-%20Ultra%20Realistic/Scalability.ini) define os detalhes das seções `@Cine` de iluminação, reflexos, sombras, vegetação, pós-processamento, efeitos e anti-aliasing (`AntiAliasingQuality@Cine`).

Na configuração local examinada, efeitos, nuvens e modelos estavam em 0 apesar dos grupos padrão em 4. `sg.CloudQuality` e `sg.ModelQuality` são específicos do cliente: só recebem override se já existirem no arquivo. Não criamos chaves desconhecidas nem alteramos quantidade de jogadores. O cliente pode ignorar/regravar grupos e CVars; a inspeção dos nomes não comprova efeito visual.

**Uso:** selecionar/reinstalar `7` exibe uma confirmação para os três arquivos, retira a camada DLSS do menu `8` e desmarca `A/G/H/J/K/T`, que alteram cor, ativam FSR Frame Generation ou reduzem qualidade/distância. Não troca DLLs nem altera `r.ScreenPercentage`; `G` é bloqueado para evitar geradores concorrentes. Outros extras ativados depois podem sobrepor o preset.

**Backups e transições:** cada ativação mantém backups locais `.astral-ultra-backup-*`. Ao trocar de perfil, usar `U` ou restaurar um backup com `R`, o instalador retira os overrides dos INIs complementares. Sem alterações externas, restaura os bytes originais; com alterações externas, preserva campos não controlados e escolhas controladas que já tenham sido mudadas fora do programa. Arquivos criados só para o Ultra são removidos se não tiverem conteúdo externo. Escritas são individuais/atômicas, com rollback de conjunto e diário de recuperação para interrupções; a recuperação exige o jogo fechado.

**Limites:** Cinematic é destinado pela Epic ao Movie Render Queue e pode causar quedas fortes de FPS, mais VRAM, ruído ou instabilidade neste MMO. Frame Generation via Streamline (`DLSS-G`) depende de GPU NVIDIA RTX compatível, driver e suporte na build do jogo; no menu interno do AION 2, o Frame Generation pode exigir DLSS/FSR selecionado e ignorar ou desativar `DLSSG` quando TSR estiver ativo. Quadros gerados não aceleram simulação ou resposta de habilidades. Não há validação visual ou benchmark em jogo. Não editamos `DeviceSetting_V2.dat`: relatos da comunidade indicam ajustes de HUD e outros dados, mas não há esquema validado. Nenhum INI substitui assets, materiais ou iluminação artística para garantir fotorrealismo.

Fontes da pesquisa: [Lumen UE 5.3](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-performance-guide-for-unreal-engine?application_version=5.3), [Scalability UE 5.3](https://dev.epicgames.com/documentation/en-us/unreal-engine/scalability-reference-for-unreal-engine?application_version=5.3), [nuvens UE 5.3](https://dev.epicgames.com/documentation/en-us/unreal-engine/volumetric-cloud-component-in-unreal-engine?application_version=5.3), [histórico e relatos do Astral Vision](https://www.nexusmods.com/aion2/mods/3), [análise comunitária do DeviceSetting](https://github.com/Darkeys14/AION2-Graphics-Studio/blob/main/docs/DeviceSetting_V2.md) e [exemplo de `@Cine` verificado na UE 5.3.2](https://qiita.com/mechamogera/items/76e24bc554386a3986c7). O índice Context7 não possui snapshot 5.3; os parâmetros centrais foram conferidos nas páginas versionadas da Epic. Um gerador indexado para AION 2 redirecionou a conteúdo alheio ao jogo e foi descartado.

### Ajustes documentados para testar separadamente

As opções abaixo ficam desligadas por padrão e não instalam recursos ausentes na build do jogo:

| Opção | Mudança | Limite |
|---|---|---|
| `H` — [Lumen econômico](Lumen%20Performance.txt) | Detail Traces desligados, probes menos densos e reflexos com downsample 2, usando escolhas High da UE 5.3 | Menos precisão; não liga Lumen nos perfis que não o habilitam |
| `J` — [Vegetação](Foliage%20Reflections.txt) | Limite de roughness dos reflexos dedicados da vegetação em 0 | Compare folhas e superfícies molhadas |
| `K` — [Sombras em multidões](Crowd%20Shadows.txt) | Retira geometria não Nanite das coarse pages | Pode perder sombras dessa geometria na neblina e efeitos semelhantes |
| `O` — [Distância extrema](Extended%20Distance.txt) | `r.ViewDistanceScale=10` separado da qualidade de iluminação | Pode piorar FPS, carregamento e travadas; `T` vence |

Compare uma opção por vez na mesma rota e batalha, observando tempos de frame, 1% lows, VRAM e efeitos visuais. Não há porcentagem de ganho comprovada no AION 2.

### Compatibilidade e efeitos de combate

A opção `E` foi removida: zerar emissores globalmente pode esconder efeitos necessários para jogar. A nova aplicação descarta `E` do estado e recompõe o arquivo pelo backup e pelas opções restantes. Atualizar o executável sozinho não altera um INI já instalado.

`S` agora mantém somente precaching de PSO/componentes e shader pipeline cache. Retiramos limites de partículas, ajustes de frame latency, streaming/carregamento/GC e a supressão de logs. Não é uma correção comprovada de stutter; os controles dependem do suporte da build e podem já estar ativos.

Nos [comentários do Astral Vision](https://www.nexusmods.com/aion2/mods/3?tab=posts), há relatos de ataques telegrafados do Ludra invisíveis, texturas borradas, congelamentos com Very Low + extras FSR/FG e artefatos nas Astral Shadows. As causas não foram confirmadas. Prefira Default Shadows para investigar artefatos, teste sem extras e preserve indicadores de combate; `T` também reduz decalques e alcance.

O instalador não força mais pools globais de VSM, virtual textures e Surface Cache pela detecção da GPU, e o perfil 7 não fixa esses limites. Perfis antigos ainda os incluem; `N` permite retirá-los da configuração gerada. A Epic documenta que overflow do pool VSM pode corromper sombras — isso é uma hipótese de diagnóstico, não a causa comprovada dos relatos.

### Novos experimentos UE 5.3 (`Y`)

Separados do `X` existente e desligados por padrão. São experimentais **neste instalador/AION 2**, não necessariamente recursos classificados como experimentais pela Epic. O [arquivo completo](Experimental%20UE5.txt) contém:

| Ajuste | Motivo e limite |
|---|---|
| `r.PSOPrecaching=1` e `r.PSOPrecache.Components=1` | Habilitam a base de precaching; já são padrão na UE 5.3 e dependem de suporte do RHI/build Windows D3D12 |
| `r.PSOPrecache.Resources=1` | Amplia o precaching para recursos; padrão desligado, pode compilar PSOs sem estados completos, aumentar RAM e tempo de carregamento |
| `r.Lumen.AsyncCompute=1` | Permite sobrepor trabalho na GPU; depende de GPU/driver/cena e também pode piorar os tempos de frame |
| `r.Lumen.Reflections.RadianceCache=1` | Reutiliza raios da iluminação em reflexos; benefício depende de superfícies com roughness 0,2–0,4; compare a imagem |

Compare `7` com e sem `Y` na mesma rota e na mesma batalha; observe FPS, 1% lows, RAM/VRAM, pop-in e falhas visuais. Desligue `Y` se piorar. Não alteramos a política de ocultar proxies enquanto PSOs compilam, quantidade de threads, timeouts, coleta de lixo ou logs neste novo conjunto. O `X` antigo continua independente e retém seus próprios riscos.

Fontes consultadas, selecionadas explicitamente para **UE 5.3** (não comprovam a versão exata nem quais CVars a build do AION 2 aceita):

- [Scalability Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/scalability-reference-for-unreal-engine?application_version=5.3): distância, AA, sombras, texturas e detalhe.
- [Lumen Performance Guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-performance-guide-for-unreal-engine?application_version=5.3): tabelas Epic, custo em cenas densas, async compute e cache de reflexos.
- [Virtual Shadow Maps](https://dev.epicgames.com/documentation/en-us/unreal-engine/virtual-shadow-maps-in-unreal-engine?application_version=5.3): SMRT, cache e custo das invalidações por personagens/vegetação.
- [Texture Streaming Configuration](https://dev.epicgames.com/documentation/en-us/unreal-engine/texture-streaming-configuration-in-unreal-engine?application_version=5.3): pools, atualização e riscos de manter todos os mips.
- [PSO Precaching](https://dev.epicgames.com/documentation/unreal-engine/pso-precaching-for-unreal-engine?application_version=5.3): suporte D3D12, recursos, proxies e consumo de memória.


### Experimental Shader Compile / PSO (`Z`)

Opção independente, desligada por padrão e embutida no executável. Aplica o [bloco solicitado](Experimental%20Shader%20Compile.txt) somente em `[SystemSettings]`, preservando todos os valores: precaching, retenção de PSOs, pool de threads, lotes de compilação e caches persistentes D3D12.

`Z` é aplicado depois de `S`, `X` e `Y`, independentemente da ordem em que você marca as teclas. Na seção `[SystemSettings]`, substitui, por exemplo, `StartupMode=2` de `S` por `1`, e `KeepLowLevel=1` de `X` por `0`. Não remove as cópias dessas opções nas outras seções; para um teste isolado, deixe `S`, `X` e `Y` desligados. Desmarcar `Z` recompõe o INI pelo backup e pelas opções restantes.

**Experimental não significa suporte confirmado na UE 5.3/AION 2.** As chaves podem ser ignoradas ou depender da versão do plugin/engine. Foram mantidos tanto o pool fixo de 16 threads quanto o percentual de 50% e os limites 4–16, conforme solicitado; isso não garante uso efetivo de 50% da CPU. Retenção de PSOs e lotes maiores podem aumentar RAM, carregamentos e travadas. Compare a mesma cena antes/depois; não há ganho de desempenho ou estabilidade medido no jogo.

### Experimental Movimentação / Latência (`M`)

Opção independente, desligada por padrão, com o [bloco solicitado](Experimental%20Movement.txt) embutido no executável. Preserva os valores nas quatro seções indicadas: `[SystemSettings]`, `[/Script/Engine.Engine]`, `[/Script/Engine.InputSettings]` e `[WindowsApplication.Accessibility]`. É aplicada por último entre as opções; conflitos na mesma seção usam os valores de `M`, sem remover cópias nas outras seções.

**As seis chaves de movimento durante cast são não verificadas para o AION 2.** Não há garantia de que sejam reconhecidas nem de que alterem animation lock, cancelamento ou movimento durante habilidades. O INI não garante mudar regras do servidor; este preset não injeta código nem contorna anti-cheat.

O bloco desliga suavização, altera escalas de entrada e desativa os atalhos/confirmações de StickyKeys, ToggleKeys e FilterKeys na configuração da aplicação — não edita o Registro do Windows. Pode mudar a sensação do mouse e afetar quem depende desses recursos de acessibilidade. Desligar URO pode aumentar trabalho de animação na CPU; paralelismo e sincronização podem piorar os tempos de frame. Não há medição de latência ou estabilidade no jogo.

Desmarcar `M` recompõe o INI usando o backup e as outras opções; feche e reabra o jogo para testar. Para isolar o efeito, comece sem outras opções de latência e compare a mesma situação.

A opção `V` foi removida, assim como `r.VSync=0` e `rhi.SyncInterval=0` do preset `M`, para preservar a escolha de VSync. Se usava `V`, reaplique seu perfil/opções ou use `U` para retirar o ajuste antigo; apenas atualizar o executável não modifica o INI já instalado. Opções removidas deixam de constar no estado na próxima aplicação.

### FSR, DLSS, XeSS e Frame Generation

**Não existe uma configuração que maximize FPS e qualidade simultaneamente.** Comece com **Quality** no menu do jogo; use Balanced/Performance se precisar de mais desempenho e aceite a perda de detalhe. DLAA, FSR Native AA e XeSS Anti-Aliasing usam resolução nativa: priorizam imagem, não ganho por renderizar menos pixels. Em cenas limitadas pela CPU, reduzir resolução pode não melhorar FPS.

**`F`: base conservadora, não um seletor de upscaler.** O [arquivo de ajustes](FSR,%20DLSS,%20XESS.txt) agora escreve CVars do plugin AMD atual nas seções principais, sem tradução automática de nomes FSR3 e sem misturar CVars com propriedades em seções de classes:

| Tecnologia | Revisão e escolha |
|---|---|
| FSR | Não fixa mais `QualityMode=0` (Native AA). Mantém vetores de movimento, mip bias e histórico em precisão completa; usa exposição da UE. Restaura os pesos documentados de transparência/roughness da máscara reativa e DeDither só em cabelo, no renderer deferred |
| DLSS | Retira presets `K` forçados em todos os modos, flags de backends e ajustes de exposição/Streamline sem validação na build do jogo. Usa os padrões da integração e deixa qualidade/preset sob controle do jogo |
| XeSS | Retira `Quality=6` (Anti-Aliasing), `Supported=1` e PreExposure experimental. Um INI não cria suporte ao XeSS. No plugin Intel atual, a UE 5.1+ também precisa sincronizar a escala de resolução com o modo; prefira o menu do jogo |

Os ajustes FSR são uma base de qualidade/estabilidade, em grande parte os próprios padrões AMD, **não um ganho de FPS demonstrado**. Histórico de maior precisão custa banda; vetores de movimento, máscara reativa e DeDither também têm custo. Os controles legados de máscara/DeDither afetam principalmente o caminho FSR 3 do plugin atual. Não forçamos nitidez, versão FSR, modelo DLSS, geração de quadros ou qualidade de upscaling através de `F`.

**`G`: geração de quadros de verdade, separada do upscaler.** O [arquivo](FSR%20Frame%20Generation.txt) grava `r.FidelityFX.FI.Enabled=1`, não `r.FidelityFX.FSR.Enabled`. Pode coexistir com DLSS **Super Resolution** quando a integração do jogo permitir, mas não com outro gerador de quadros. Antes de ativar `G`, desligue **DLSS/XeSS Frame Generation** no jogo e reinicie. O instalador avisa, mas não detecta todos os provedores nem força a troca de swap chain.

`G` usa `r.FidelityFX.FI.AllowAsyncWorkloads=0`: a AMD documenta que interpolação assíncrona pode melhorar throughput, mas força extração de UI, com possível piora de transparências no HUD. Escolhemos execução síncrona para priorizar a interface; isso pode custar FPS e não garante ausência de artefatos. O modo de composição e o backend restantes continuam sendo os do jogo. Frame Generation não corrige CPU lenta, baixa taxa de quadros reais ou latência de entrada.

**Atualização:** reaplique o perfil/opções para substituir os ajustes gerados pelas versões anteriores. Desmarcar `F`/`G` retira seus overrides e volta aos valores do backup original; não força o recurso desligado se ele já estava ligado no backup. `G` antigo ligava FSR Upscaling, não a chave FI. As escolhas de ativação, qualidade e escala em `[/Script/Engine.RendererSettings]` são preservadas quando o jogo regrava o arquivo, inclusive com `G` marcado. Outras seções e `GameUserSettings.ini` não são capturadas por esse mecanismo.

Não trocamos DLLs, injetamos plugins ou instalamos modelos. Versão da UE não determina a versão dos plugins embarcados; o jogo pode ignorar ou bloquear estas CVars. Compare a mesma rota com `F` ligado/desligado, incluindo vegetação, partículas, transparências e HUD; avalie tempos de frame e 1% lows, não apenas FPS com quadros interpolados.

Fontes oficiais consultadas:
- [AMD: guia atual do plugin Unreal FSR](https://gpuopen.com/learn/ue-fsr/) — modos, máscara reativa, exposição, separação de FI e riscos da composição assíncrona.
- [NVIDIA: DLSS e plugins Unreal](https://developer.nvidia.com/rtx/dlss) — suporte e versões; não significa que o AION 2 inclua o plugin mais recente.
- [NVIDIA: presets dependem de conteúdo/modo](https://developer.nvidia.com/blog/nvidia-dlss-updates-for-super-resolution-and-unreal-engine/) — referência de 2023; os presets antigos não são recomendação de modelo atual.
- [Intel: guia oficial do plugin XeSS](https://github.com/GameTechDev/XeSSUnrealPlugin/blob/main/README.md) — modos, exposição, requisitos de escala e recomendação de usar a API integrada no jogo.

### DLSS 5 e plugin embutido (`8.6.0-NGX310.6.0`)

A [NVIDIA anunciou AION 2 entre os jogos previstos para DLSS 5](https://www.nvidia.com/en-us/geforce/news/dlss5-breakthrough-in-visual-fidelity-for-games/). Na [entrevista de setembro de 2026](https://wccftech.com/aion-2-qa-dlss-5-console-cross-play/), o diretor informou que a integração ainda estava em desenvolvimento. Os arquivos do cliente Steam atual embarcam UE `5.3.0` com o plugin NVIDIA **`8.6.0-NGX310.6.0`** (`Streamline 2.11.1`): `nvngx_dlss.dll`, `nvngx_dlssd.dll` (Ray Reconstruction) e `nvngx_dlssg.dll` v`310.6.0.0` (DLSS 4.5 + Multi Frame Generation).

Não há DLSS 5 nesta build; este instalador não troca DLLs e não injeta plugins na pasta do jogo (risco com NCGuard/`bb64.dll`). Para qualidade máxima com DLSS 4.5 sobre o perfil `7- Ultra Realistic`, selecione o preset **`Ultra Realistic DLSS (310.6)`** na aba **DLSS [F2]** (ou menu `8`), que ativa Super Resolution Quality, Preset `K`, Ray Reconstruction (`r.NGX.DLSS.DenoiserMode=1`), FG 3x e `bAllowOTAUpdate=True`.

### Perfis DLSS do documento fornecido (`8`)

São uma camada independente sobre o perfil gráfico `1`–`7`, não novos níveis de qualidade. Podem ser usados também sem perfil gráfico. O menu permite aplicar, personalizar ou desativar essa camada.

| Perfil | Super Resolution solicitado | Modelo SR | Geração de quadros | Distância |
|---|---|---|---|---|
| PvP | Pelo jogo | NVIDIA App/jogo | Desligada | Sem override |
| Equilíbrio | Pelo jogo | NVIDIA App/jogo | 2x | Sem override |
| PvE | Pelo jogo | NVIDIA App/jogo | 4x | Sem override |
| Mass Combat | Pelo jogo | NVIDIA App/jogo | Desligada | 2x |
| High Astral + Mass Combat | Pelo jogo | NVIDIA App/jogo | Até 6x | 10x experimental |
| Ultra Realistic DLSS (310.6) | Quality (66,67%) + Ray Recon | K (`11`) + OTA | 3x (`Frames=2`) | Sem override |

O Mass Combat reduz iluminação, reflexos e sombras, mantém os emissores em 1 e usa LOD padrão para personagens. O orçamento de texturas vem do jogo ou do backup original. Em 4K, comece com DLSS Balanced no jogo e compare 2x e 3x na mesma batalha, acompanhando frametime e indicadores de combate.

O High Astral + Mass Combat usa High/Astral Shadows/Lumen OFF/Astral Clouds como base, solicita vegetação/grama com alcance 2x, sombras SMRT 8/4, distância 10x e até 6x FG. O jogo pode ignorar as CVars; FG 6x depende de suporte. Os extras O e T têm precedência sobre a distância. Reaplique os presets pelo menu 8 para atualizar um perfil já instalado.

No AION 2, ajuste **Mass Combat Quality, View Distance e Character Quality no máximo**; nenhuma chave INI comprovada para a contagem de personagens é fabricada. Para o modelo de Frame Generation voltado a desempenho, use o NVIDIA App quando essa opção estiver disponível. Não trocamos DLLs, não instalamos DLSS 5 e não garantimos compatibilidade com anti-cheat.


**Personalizar perfil DLSS atual** oferece:

- Escala pretendida: pelo jogo ou DLAA/nativo 100%, Quality 66,6667%, Balanced 58%, Performance 50% e Ultra Performance 33,3333%.
- Modelo Super Resolution: jogo/NVIDIA App, Automático (0), J (10), K (11), L (12) ou M (13). Não oferecemos modelos legados, obsoletos ou reservados. O guia NVIDIA recomenda K para DLAA/Quality/Balanced, M para Performance e L para Ultra Performance.
- Frame Generation: desligado ou multiplicadores 2x–6x, escrevendo de um a cinco quadros extras. 5x/6x exigem integração compatível; oferecer uma configuração não detecta suporte nem desbloqueia hardware.
- Distância: sem override, 2x, 3x, 5x ou 10x. Nenhum valor supera limites de visibilidade do servidor.

Aplicar uma camada DLSS desmarca `G`, desliga FSR Frame Interpolation e solicita DLSS como único upscaler, desligando FSR/XeSS SR. Enquanto estiver ativa, `G` é bloqueado para evitar geradores concorrentes; desative outros geradores pelo menu do jogo. Desativar no menu `8` recompõe o INI sem essa camada; `U` também a remove. O jogo e o NVIDIA App podem ignorar ou sobrescrever as solicitações.

**NVIDIA App:** em Gráficos → AION 2 → configurações do driver, use os overrides disponibilizados para modelos e Frame Generation. Para testar somente o INI, deixe os overrides controlados pelo aplicativo 3D. Os modelos FG A/B/C e o modo Dynamic ficam no NVIDIA App, quando disponíveis; não inventamos uma CVar para eles. FPS interpolado não acelera habilidades ou simulação.

**Mass Combat máximo:** ajuste Mass Combat Quality, View Distance e Character Quality no menu do jogo. O documento não identifica uma chave INI comprovada para quantidade de personagens; o instalador não fabrica uma. As recomendações de menu do documento são: texturas Very High, exibição de partículas de outros jogadores reduzida, aparência igual para outros jogadores ligada, sombras/GI/reflexos Low e efeitos Medium. Reflex ON + Boost depende da opção disponível no jogo.

**Diagnóstico (`9`):** consulta nomes, versões e caminhos das DLLs `nvngx*`/`sl.*` do AION 2 Steam em execução, sem substituí-las. A outra ação pesquisa nomes de chaves Mass/Combat/Crowd/Character/distância/visibilidade nos `.ini` da pasta selecionada. Encontrar uma chave é uma pista, não prova sua função ou seu valor máximo.

Fontes técnicas: [presets do SDK DLSS](https://github.com/NVIDIA/DLSS/blob/main/include/nvsdk_ngx_defs.h), [guia Streamline DLSS](https://github.com/NVIDIA-RTX/Streamline/blob/main/docs/ProgrammingGuideDLSS.md), [guia DLSS Frame Generation](https://github.com/NVIDIA-RTX/Streamline/blob/main/docs/ProgrammingGuideDLSS_G.md) e [notas NVIDIA App](https://www.nvidia.com/pt-br/software/nvidia-app/release-highlights/).



### Steam Launch Options

Cole manualmente em **Steam > AION 2 > Propriedades > Geral > Opções de inicialização** (também acessível na aba **Dicas [F6] > Steam Launch Options** dentro do app):

- **Recomendadas pelo mod (`Additions.txt`):**
  ```text
  -xgeshadercompile -nothreadtimeout
  ```
- **Base segura (UE 5.3 DX12):**
  ```text
  -dx12 -nosplash -nothreadtimeout
  ```
- **CPU fraca / poucos núcleos (2–4 cores ou clock baixo):**
  ```text
  -dx12 -nosplash -nothreadtimeout -AsyncLoadingThread -NoVSync
  ```
- **Xeon / muitos núcleos com clock baixo (ex.: Intel Xeon E5-2699 v3, 18c/36t):**
  ```text
  -dx12 -nosplash -nothreadtimeout -AsyncLoadingThread -foregroundworkers=8
  ```
  Use junto do perfil `W- Mass PvP Max Vision` (`a.ParallelAnim*=1`). Em 36 threads, `-USEALLAVAILABLECORES` já é o comportamento padrão da UE 5.3 Shipping e pode gerar contenção de locks — compare com e sem `-foregroundworkers=6..12`. No Windows (fora da Steam), mantenha plano de energia **Alto Desempenho** e, se houver micro-stutter, teste afinidade em núcleos físicos pares (sem HT) / prioridade Alta pelo Gerenciador de Tarefas.

| Parâmetro UE 5.3 | Função e observação para builds Shipping |
|---|---|
| `-dx12` / `-d3d12` | Força RHI DirectX 12 (exclusivo no AION 2: o cliente cozinha apenas `PCD3D_SM6`) |
| `-nothreadtimeout` | Desativa timeout da render thread em travadas longas (algumas builds Shipping ignoram) |
| `-nosplash` | Pula a tela inicial de splash |
| `-AsyncLoadingThread` | Dedica thread separada para carregamento assíncrono de assets (se suportado pelo cliente) |
| `-USEALLAVAILABLECORES` | Pede uso de todos os núcleos na TaskGraph (redundante na UE 5.3 Shipping) |
| `-foregroundworkers=N` | Ajusta quantidade de worker threads de primeiro plano na TaskGraph |
| `-PreferredProcessor=N` | Define núcleo preferencial de afinidade na engine |
| `-NoVSync` / `-NoVerifyGC` | Força `r.vsync=0` na inicialização / desativa checagens de GC (foco Dev) |
| `-xgeshadercompile` | Flag herdada do mod; usada em build distribuída XGE e geralmente ignorada em Shipping |

**Evite flags incompatíveis, inexistentes ou arriscadas com anti-cheat:** `-dx11`/`-d3d11` (`DefaultEngine.ini` do AION 2 remove `PCD3D_SM5`), `-high` (é da Source Engine), `-malloc=system`/`-malloc=mimalloc` (alocador já fixado na build Shipping), `-availablecores`/`-workerthreads`/`-maxthreads` (não são flags padrão UE 5.3), `-onethread`/`-norhithread` (cortam multithread de renderização) e wrappers `cmd /c start /high %command%` (risco de bloqueio por anti-cheat).

### Distance View Low e experimental

São opções separadas: só entram no `Engine.ini` se você as marcar, e valem mais que os perfis e que os ajustes do jogo.

- **Distance View Low** (`T`) reduz a distância de desenho e de detalhe de players, mobs, objetos, vegetação, terreno, sombras, luzes e decalques. As chaves estão em [Distance View Low.txt](Distance%20View%20Low.txt). Mobs e players aparecem mais perto. Não há confirmação de quais dessas chaves o AION 2 respeita.
- **Experimental** (`X`) testa uma troca de memória por menos travadas e mais nitidez. Recomendado com 8 GB de VRAM ou mais. As chaves constam na [referência de variáveis de console da Epic](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-console-variables-reference), mas seu efeito e a versão exata da engine do AION 2 não foram confirmados:

| Chave | Efeito |
|---|---|
| `r.CreateShadersOnLoad=1` | Cria os shaders ao carregar, e não no primeiro uso. A Epic diz que pode reduzir travadas e usa mais memória. O gerador de configurações do [NotMeter](https://notmeter.com/optimization.html) para o AION 2 também usa |
| `D3D12.PSOPrecache.KeepLowLevel=1` | Mantém na memória os PSOs pré-compilados do D3D12. A Epic diz que usa mais memória e reduz travadas ([PSO precaching](https://dev.epicgames.com/documentation/unreal-engine/pso-precaching-for-unreal-engine)) |
| `gc.TimeBetweenPurgingPendingKillObjects=120` | Espera 120 s entre as limpezas de objetos, em vez de 61,1 s: menos picos, mais memória retida. O NotMeter usa 120 como base |
| `r.MaxAnisotropy=16` | Filtro anisotrópico 16x: texturas mais nítidas em ângulo, com custo pequeno de GPU |

### Memória da GPU

O programa configura orçamentos de memória, não um limite para toda a VRAM usada pelo jogo. Ele lê a memória dedicada pelo DXGI e grava `r.Streaming.PoolSize`, `r.Streaming.MaxTempMemoryAllowed` e `r.Nanite.Streaming.StreamingPoolSize`; a soma dos pools de texturas e Nanite é limitada a 50% da VRAM detectada. Outros recursos da GPU também consomem memória. Esses valores vencem os pools fixos de um perfil ou opção.

| VRAM | Pool de texturas | Memória temporária | Pool Nanite |
|---|---|---|---|
| 15 GB ou mais | 3072 MB | 384 MB | 256 MB |
| 11 a 15 GB | 2048 MB | 256 MB | 256 MB |
| 7 a 11 GB | 1750 MB | 224 MB | 256 MB |
| 5 a 7 GB | 1300 MB | 160 MB | 192 MB |
| 3 a 5 GB | 900 MB | 128 MB | 128 MB |
| menos de 3 GB | 700 MB | 128 MB | 128 MB (cortado para caber em 50%) |

Os perfis antigos também incluem limites de virtual textures, sombras e Lumen. A detecção da GPU agora ajusta apenas streaming de texturas/Nanite, sem impor limites globais adicionais de VSM, virtual textures ou Surface Cache. O perfil 7 não contém esses cortes; `S` não força mais pools fixos ou cache de I/O.

**`N` — memória pelo jogo/original:** retira da configuração gerada os overrides de memória/streaming dos perfis e do instalador, restaurando os valores existentes no primeiro backup, inclusive `[TextureStreaming] PoolSizeVRAMPercentage`. Sem valor explícito no backup, deixa a chave ausente para o jogo decidir. Não significa memória ilimitada, não recupera configurações de outras seções e não desliga os experimentos de compilação/GC de `X`/`Z`. Desmarcar `N` reaplica os orçamentos normais; `U` restaura o original completo.

A NCSOFT não confirma que o jogo respeite essas chaves; o teto é um limite de orçamento da engine, não uma garantia medida. Se faltar textura ou aparecer pop-in, desinstale tudo para voltar ao original.

## Backups e somente leitura

Os arquivos ficam em `%LOCALAPPDATA%\AION2\Saved_Steam\Config\Windows`:

| Arquivo | Conteúdo |
|---|---|
| `Engine.ini` | Configuração usada pelo jogo |
| `Engine.ini.original.bak` | Cópia feita na primeira execução, base de cada instalação |
| `Engine.ini.backup-*` | Backups criados com a tecla `B` ou automaticamente (`-auto`), quando o arquivo mudou fora do programa |
| `Engine.ini.astralvision.json` | O que está instalado |
| `GameUserSettings.ini` / `Scalability.ini` | Grupos e qualidade complementar do perfil 7 |
| `*.astral-ultra-backup-*` | Backups dos INIs complementares antes dos overrides |
| `Engine.ini.astral-ultra.json` / `Engine.ini.astral-ultra.pending.json` | Registro de overrides e diário de recuperação (não editar) |
| `.astralvision.lock` | Arquivo do bloqueio por pasta (não apagar enquanto o programa estiver aberto) |

O instalador mantém um bloqueio do sistema operacional por pasta: uma segunda janela ou gravação pela API recebe erro de pasta ocupada, em vez de gravar em paralelo. Não apague `.astralvision.lock` enquanto o programa estiver aberto; se ele encerrar inesperadamente, o sistema operacional libera o bloqueio, mesmo que o arquivo permaneça.

Os backups usam timestamps únicos para não substituir cópias criadas em sequência rápida. Se outro programa alterar o destino enquanto o instalador tenta novamente uma substituição de arquivo, a operação é abortada sem sobrescrever essa alteração.

O perfil é mesclado ao arquivo: as seções que o jogo grava, como `[Core.System]`, são mantidas. Ativação, qualidade e escala dos upscalers em `[/Script/Engine.RendererSettings]` acompanham o arquivo atual quando ele é alterado fora do instalador, inclusive quando o jogo remove uma chave. Essa captura ignora overrides que continuam iguais aos do perfil instalado, para não tratá-los como escolhas do jogo. Outras mudanças feitas pelo jogo depois do primeiro backup não entram numa nova instalação, mas ficam salvas na cópia `-auto`.

A página do mod orienta marcar o `Engine.ini` como somente leitura, para o jogo não regravá-lo. Nesse caso o jogo também não consegue salvar mudanças de upscaler ou de Frame Generation; se isso acontecer, desmarque com a tecla `P`, mude no jogo e marque de novo.

### Editar outros arquivos `.ini`

Use **`I`** para editar arquivos existentes como `GameUserSettings.ini`, `Scalability.ini` ou `Input.ini`, quando estiverem **na mesma pasta do `Engine.ini` selecionado**. O programa não procura subpastas, não segue links simbólicos e não inventa chaves específicas do AION 2.

1. Feche o jogo e escolha `I`, o arquivo e **Editar uma chave existente**.
2. Escolha a seção/chave, informe o novo valor e confirme a gravação. Entrada vazia cancela.
3. Para desfazer, use `I` → mesmo arquivo → **Restaurar um backup**.

Cada gravação salva uma cópia byte a byte em `<arquivo>.astral-backup-*`; restaurar também guarda o estado anterior. O editor preserva codificação, quebras de linha e somente leitura, sem reformatar outras chaves, comentários ou arrays. Chaves escalares ambíguas/repetidas não são editadas.

`B` continua exclusivo do `Engine.ini`, enquanto `U` e `R` também retiram os overrides aplicados pelo perfil 7 em `GameUserSettings.ini` e `Scalability.ini`; edições manuais nesses arquivos têm backups independentes no menu `I`. Valores inválidos podem impedir a inicialização do jogo; uma edição manual não garante que a build respeite a configuração.


## Assinatura

Cada release é compilada no GitHub Actions e assinada com o mesmo certificado autoassinado fixo (`CN=Astral Vision - Release`, thumbprint `C9DED1BED29518F899115B0DB13A5FE46A25DDEA`), acompanhada de carimbo de tempo oficial da DigiCert (`http://timestamp.digicert.com`).

O certificado público fica embutido no programa e assinado no `.exe`. A chave privada fica protegida nos Secrets do repositório no GitHub (`SIGNING_PFX_BASE64`) e é utilizada exclusivamente na etapa de assinatura do GitHub Actions.

Até você instalar o certificado, o Windows pode alertar sobre editor desconhecido. Ao instalar o certificado uma vez neste usuário (pela tecla `C` ou na confirmação da primeira execução), o Windows passa a reconhecer todas as releases oficiais como confiáveis, sem novos alertas do SmartScreen.

## Linha de comando

```text
AstralVision.exe [--ini CAMINHO\Engine.ini] [--profiles PASTA]
```
Se houver pastas de perfil ao lado do `.exe`, elas têm prioridade sobre as embutidas.

### Rodar via Python

Para a interface Textual, instale a dependência listada em [requirements.txt](requirements.txt) (sem `textual`, o script cai para a TUI ANSI de fallback):

```powershell
pip install -r requirements.txt
python astral_vision.py
```
## Compilar

São necessários Windows, Python 3.14, PowerShell 7 e o Visual Studio Build Tools com C++:

```powershell
./build.ps1
```

O script cria um ambiente isolado em `%LOCALAPPDATA%\AstralVisionBuild`, compila com o Nuitka em modo onefile e assina o `AstralVision.exe` com carimbo de tempo da DigiCert. Para usar outro certificado local, informe `-CertThumbprint`.

O build verifica explicitamente os códigos de saída dos comandos externos e interrompe em caso de falha. A senha do certificado preserva os espaços em branco, inclusive no início e no fim; informe o valor exato.

O `.exe` é um arquivo só: os perfis (`1-` a `7-`), os arquivos de opção `.txt` (incluindo `Experimental UE5.txt`) e o certificado público vão embutidos pelo `build.ps1`, sem DLL nem pasta ao lado. O build falha se faltar um arquivo de opção listado; as pastas de perfil são copiadas quando presentes.

Cada push na branch `main` gera automaticamente uma nova release `v1.0.N` pelo workflow [release.yml](.github/workflows/release.yml), compilando e assinando com o certificado fixo dos Secrets do repositório.

## Avisos

- Os perfis 1–5 e as opções originais são do mod [Astral Vision](https://www.nexusmods.com/aion2/mods/3), de seu respectivo autor. Clear Visuals, Ultra Realistic e os conjuntos experimentais são adições deste instalador.
- Este projeto não é oficial nem afiliado à NCSOFT. Não encontramos uma posição oficial sobre o uso de `Engine.ini` modificado com o anti-cheat do jogo: use por sua conta e risco.
