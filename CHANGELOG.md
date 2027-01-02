# Changelog

## v1.0.88 (02/01/2027)

- **Anti-fantasma mais forte no DLSS 5 ao vivo.** Com a caixa **Acompanhar os quadros do jogo** marcada, o efeito do modelo agora sai também em volta de tudo que se moveu desde o quadro que o modelo tratou, e não só no ponto exato. O resultado do modelo também fica preso às cores que a vizinhança tinha na entrada, para não trazer de volta o rastro de um número de dano ou aviso que já saiu dali.
- **Nova opção `D5`: jogo preparado para o DLSS 5 ao vivo.** Limita o AION 2 a 60 quadros renderizados por segundo e desliga borrão de movimento, granulação e franja de cor. Medido numa área pesada em 3840×2160 na RTX 5070, com o jogo sem limite: o modelo em Qualidade máxima levou cerca de 3 segundos por quadro, porque o jogo ocupa a GPU inteira. O ganho da opção ainda não foi medido; vale depois de reiniciar o jogo.
- **Correção:** com o modelo levando mais de 2 segundos por quadro, a tela do Astral mostrava 0 quadros/s e o registro ficava sem a linha de desempenho.

---

## v1.0.87 (02/01/2027)

- **Overlay ligado aos quadros do jogo.** A geração de quadros própria do Astral saiu: borrava a imagem. No lugar, com a caixa **Acompanhar os quadros do jogo** marcada (padrão), cada quadro que o jogo mostra vai à tela na hora, inclusive os que o gerador de quadros do próprio jogo cria, somado ao efeito do último quadro que o modelo terminou. Testado dentro do AION 2 em 3840×2160 na RTX 5070: Qualidade máxima do DLSS 5 mostra cerca de 53 quadros por segundo com o modelo a 6 (sem a caixa, só os 6 do modelo iriam à tela), e Equilibrado mostra 60 com o modelo a 21, sem borrão. Onde algo se moveu desde o quadro do modelo, o efeito não entra, para não deixar fantasma.

---

## v1.0.86 (02/01/2027)

- **DLSS 4.5 ao vivo.** O bloco do DLSS 5 ao vivo ganha um seletor de modelo: DLSS 5 ou DLSS 4.5 com os modelos K, L ou M. O DLSS 4.5 usa o `nvngx_dlss.dll` mais novo do cache do Astral (baixa se faltar) e roda em modo DLAA sobre a imagem capturada. As predefinições A, B e C do DLSS Frame Generation continuam só dentro do jogo, pelo **No Driver NVIDIA**.
- **Geração de quadros ligada por padrão.** Medido com o jogo em 99% de GPU, nenhum preset chega a 60 quadros do modelo sem ela (o mais leve fica em 50 a 55); com ela todos mostram 60, que é o máximo de um monitor de 60 Hz.
- **Texturas mais nítidas.** Nova opção `TX` nos perfis: filtro anisotrópico 16x e sem viés de mip. Vale depois de reiniciar o jogo.

---

## v1.0.85 (02/01/2027)

- **Quadros gerados sem imagem dupla.** Onde o movimento estimado não casa os dois quadros do modelo, o quadro gerado passa a mostrar só o quadro mais próximo no tempo, em vez de misturar os dois.
- **Registro da sessão anterior.** Ao ligar, o `dlss5_live.log` antigo é guardado como `dlss5_live.anterior.log`.
- **Limite medido.** Com o AION 2 em 4K e a memória de vídeo quase cheia (11,2 de 12,2 GB na RTX 5070, com Photoshop, CorelDRAW e navegador abertos), o Qualidade máxima entrega de 5 a 14 quadros do modelo por segundo. A geração de quadros vai até 6x, então abaixo de 10 quadros do modelo ela não chega a 60.

---

## v1.0.84 (02/01/2027)

- **Geração de quadros até 6x, com vsync.** Com a caixa **Gerar quadros** marcada, o Astral passa a mostrar um quadro a cada atualização do monitor, sincronizado com ele, em vez de só dobrar os quadros do modelo. Entre dois quadros do modelo entram até 5 quadros gerados (6x). Em um monitor de 60 Hz, qualquer preset que entregue 10 quadros por segundo ou mais chega a 60 mostrados, inclusive o Qualidade máxima. Quanto mais quadros gerados por quadro do modelo, maior o atraso e mais visível o rastro em movimento rápido.

---

## v1.0.83 (02/01/2027)

- **DLSS 5 ao vivo mais rápido com o jogo aberto.** No teste dentro do AION 2, o jogo passava de 80 quadros por segundo e a janela do Astral mostrava cerca de 25, porque o jogo sozinho ocupa 99% da GPU. Medido com o jogo rodando, em 3840×2160 na RTX 5070: o preset Equilibrado (o ajuste da v1.0.82) mostra 31 quadros por segundo, o Desempenho (novo padrão) 45 e o Ultra desempenho 49. O monitor de 60 Hz limita a captura a 60. Pedir prioridade de GPU ao Windows não mudou nada nas medições e ficou de fora. Limitar o FPS do jogo a 60 libera GPU para o modelo. O registro ganha a cada 5 s uma linha `desempenho:`.
- **Geração de quadros.** A caixa **Gerar quadros** faz o Astral criar um quadro intermediário entre dois quadros do modelo, com o movimento que ele já estima da imagem. Só entra quando o modelo entrega bem menos quadros do que o monitor mostra. Acrescenta cerca de meio quadro de atraso e pode deixar rastro em volta de objetos rápidos.
- **Presets.** Cinco presets substituem os seletores de modelo e resolução: Ultra desempenho (B em 33%), Desempenho (B em 50%, o padrão), Equilibrado (A em 50%), Qualidade (A em 75%) e Qualidade máxima (A em 100%). Os mais baixos gastam menos GPU.
- **Início automático.** O botão **Ligar sozinho com o AION 2** cria uma tarefa de logon com direitos de administrador, que liga o DLSS 5 ao vivo quando o jogo abre e desliga quando ele fecha, mesmo com o Astral fechado. O risco de anti-cheat passa a valer toda vez que o jogo abre, sem clique.
- **Testado no AION 2.** Em 3840×2160 na RTX 5070, a captura, o modelo e a janela funcionaram com o NCGuard ativo, em uma sessão de cerca de um minuto. Uma sessão não prova que o NCGuard nunca vai reagir.

---

## v1.0.82 (02/01/2027)

- **DLSS 5 ao vivo (F2, bloco 4).** O Astral captura a janela do AION 2 por fora, roda o modelo DLSS 5 da NVIDIA em cada quadro e mostra o resultado em uma janela acima do jogo. Não usa OptiScaler, não grava na pasta do jogo e não carrega nada no processo dele. Há dois modelos (A, de qualidade, e B, mais leve) e três resoluções para o modelo (50, 75 e 100%). Exige RTX série 50, Windows 10 2004 ou mais novo e jogo em SDR. Custa FPS e adiciona atraso.
- **O que foi e o que não foi testado.** O motor foi validado na RTX 5070 com uma janela de teste: em 3840×2160, o modelo A a 50% levou 6,9 ms por quadro com a GPU livre. Dentro do AION 2 ainda não foi testado. O NCGuard pode detectar a janela sobreposta, e a NCSOFT prevê banimento permanente por "programas não autorizados": use por sua conta e risco.
- **Executável único.** A release volta a publicar só o `AstralVision.exe`, sem ZIP. Ele desempacota uma vez por versão em `%LOCALAPPDATA%\AstralVision\runtime\<versão>` e apaga as versões anteriores dessa pasta. A atualização a partir da v1.0.81 e anteriores troca o executável no mesmo lugar; as DLLs antigas e a pasta `profiles` podem ser apagadas à mão.
- **Monitor de Foco:** a instalação passa a copiar só o `AstralVision.exe`. Antes copiava tudo o que estivesse na pasta dele.

---

## v1.0.81 (02/01/2027)

- **OptiScaler removido do Astral.** A F2 não instala mais o OptiScaler no jogo, o botão **Via OptiScaler** saiu e o pacote volta a ter cerca de 17 MB. No teste com o AION 2, o passe DLSS 5 chegou a iniciar e a sessão do jogo terminou em seguida. Quem instalou pela v1.0.80 encontra **Remover OptiScaler do jogo** no bloco 4 da F2.
- **Sem DLSS 5 por troca de DLL.** O **In-Game Replace 4.5+** atualiza só as DLLs que o jogo já usa. O cliente do AION 2 não traz a integração de renderização neural, por isso o Astral não oferece instalação do DLSS 5 por essa rota.

---

## v1.0.80 (02/01/2027)

- **DLSS 5 no jogo pelo OptiScaler embutido (F2, bloco 4):** novos botões **Instalar no jogo (OptiScaler)** e **Remover do jogo**. O Astral passa a trazer o OptiScaler DLSS-NR 0.2.0-patch1 no próprio pacote e copia também a `nvngx_dlssnr.dll` da NVIDIA. O jogo passa a carregar uma DLL de terceiros: o NCGuard pode impedir a abertura ou punir a conta, e o Astral não oculta nem contorna o anti-cheat. Com o componente instalado, o resumo mostra a última linha `DLSS-NR` do log do OptiScaler como prova de que o passe neural rodou.
- **DLSS 4.5 pelo OptiScaler (F2, bloco 1):** o novo botão **Via OptiScaler** aplica o preset escolhido e grava o modelo SR de cada modo de qualidade (K, M e L no Recomendado). O modelo de Frame Generation A/B/C continua só no driver.
- **Pacote maior:** o ZIP do Astral cresce cerca de 130 MB por incluir o OptiScaler.

- **Aba Live (`F8`) removida**, com o overlay, as opções `--live` / `--overlay` e os atalhos globais. Nos testes com o indicador da NVIDIA, o AION 2 só trocou de modelo DLSS ao reiniciar, então a aba não conseguia aplicar nada em tempo real. As demais abas continuam iguais. Backups `-live` antigos seguem em `F5`; um estado salvo por "Liberar menu" passa a valer como "sem camada DLSS".
- **F2 → No Driver NVIDIA com o jogo aberto:** o aviso agora pede para reiniciar o jogo. A orientação anterior (alternar o upscaler no menu) não trocava o modelo.
- **F2 → Preset neural DLSS 5:** o seletor abre no preset que já está gravado no driver, em vez de "Padrão", que desligava o override ao aplicar. O resumo avisa quando o cliente não traz `nvngx_dlssnr.dll` (o driver só guarda a preferência) e pede reinício ao aplicar com o jogo aberto.
- **`R5- RTX 5070 Ultra Smooth`:** Quality e Balanced passam do modelo M para o K, como a NVIDIA recomenda e como já fazia o preset "Recomendado" da F2. Performance segue em M e Ultra Performance em L. Os demais perfis passaram na auditoria sem chaves em conflito.

## v1.0.79 (01/01/2027)

- **Correção de estabilidade na F8 e nos testes:**
  - `astral_tui.py`: reinicia o temporizador `_driver_refresh_at` após cada gravação/restauração do perfil NVIDIA DRS (em `F2` e `F8`), evitando que `_live_tick()` faça uma releitura imediata redundante logo após gravar.
  - `test_astral_tui.py` e `test_dlss_swapper.py`: elimina race condition no teste `test_live_reload_compare_apply_and_undo` em runners lentos e isola `test_latest_preserves_newer_and_unidentified_game_dll` quando `AION2.exe` está aberto localmente.
- **Dependências atualizadas:**
  - `build.ps1`: atualizado `nuitka` de `4.4.4` para `4.5.2` (com `textual==8.2.8` e `zstandard==0.26.0` confirmados nas versões mais recentes e atualização eager das transitivas no venv de build).
  - CI (`.github/workflows/release.yml`): atualizado `actions/cache` de `v5` para `v6` (com `actions/checkout@v7` e `actions/setup-python@v7` já nas versões mais recentes).
- **Documentação atualizada (`README.md` e `Dicas [F6]`):**
  - Nova seção dedicada **`Live [F8]`** no [README.md](README.md) (corrigindo também a âncora quebrada do sumário de `[F2]`) documentando o painel reorganizado, o espelho ao vivo da marca d'água NGX (`ngx_overlay_reader.py`), Auto Reload, monitor de origem com reaplicação segura (`-live`), fila, driver ao vivo e atalhos globais.
  - Adicionado tópico **`Live (F8) e Espelho NGX`** na aba interna **`Dicas [F6]`** (`astral_vision.py`) e documentadas as flags de CLI `--live`, `--install-focus-boost` e `--uninstall-focus-boost`.
  - Removidas referências desatualizadas a `Ray Reconstruction` / `DenoiserMode=1` nos textos de `7- Ultra Realistic`, `R5- RTX 5070 Ultra Smooth` e `[DL]` no `README.md` (em alinhamento com os presets atuais).

---

## v1.0.77 (01/01/2027)

- **F8 reorganizada:** painel de acompanhamento (seleção F2, driver NVIDIA, INIs, CPU e indicador NGX) com **Configurar • F2** e **Controles** para cores, CPU, fila e restauração.
- **CI:** `actions/cache@v5` (Node.js 24), eliminando o aviso de descontinuação do Node.js 20 nos runners do GitHub Actions; teste da fila F8 mais estável.

---

## v1.0.76 (31/12/2026)

- **Espelho ao vivo do indicador NGX na aba `Live Tuning [F8]`:** novo módulo `ngx_overlay_reader.py` captura somente o canto inferior esquerdo via `BitBlt` GDI (DPI-aware, sem `OpenProcess`, sem injeção e 100% seguro frente ao NCGuard) e decodifica em Python puro a fonte bitmap 8×13 da marca d'água oficial NVIDIA NGX (`ShowDlssIndicator=1024`).
- Exibe no topo da aba `[F8]` (atualizado a cada 2 s em thread de fundo) o preset real em execução (`Render Preset`), versão/override (`DLSS ... (nvapp_override)`), resolução interna → saída, API/HDR (`D3D12 HDR`), `AppID` e `Autoexposure`, preservando a última leitura com horário durante `Alt+Tab`.

---

## v1.0.74 (31/12/2026)

### Live Tuning (`[F8]`), Driver NVIDIA ao vivo e correção de fechamento em `[F2]`

- **Nova aba `Live Tuning [F8]` (`--live` abre direto):**
  - **Troca rápida de DLSS SR no Driver NVIDIA em 1 clique** (`SR K`, `SR M`, `SR L`, `SR Rec.`, `Pelo jogo`) + botão **Driver NVIDIA** (SR, FG `A/B/C` e DLSS 5 Neural) com backup reversível automático (`Restaurar driver`), sem alterar `Engine.ini` nem exigir fechar o AION 2. Para ativar o novo preset SR na tela sem reiniciar, basta alternar `DLSS → outro upscaler → DLSS` no menu gráfico do jogo.
  - **Switch `Indicador DLSS na tela (NVIDIA NGX)`:** liga/desliga oficialmente `ShowDlssIndicator = 1024` (`HKLM\SOFTWARE\NVIDIA Corporation\Global\NGXCore`) para conferir na tela a versão, o preset ativo (`K`/`M`/`L`) e a resolução interna.
  - **`Liberar menu (INI)`:** remove do `Engine.ini` overrides de escala, upscaler, modelos SR, FG, Reflex e distância que conflitam com o menu gráfico nativo do AION 2 (fica na fila até o jogo fechar se estiver aberto).
  - **Fila inteligente para INIs/perfis (Batata, CPU Low IPC, árvore ou F2):** agenda com backup e aplica automaticamente assim que o AION 2 fecha (com cancelamento e `Restaurar INI`).
  - **Cores ao vivo (`Magnification.dll`):** prévia imediata de contraste, saturação e brilho com `A/B • original`, restauração ao sair e atalhos globais opcionais (`Ctrl+Alt+B` cores, `Ctrl+Alt+R` reler INIs, `Ctrl+Alt+T` seleção A/B).
  - **Monitoramento e comparação:** leitura de CPU a cada 2 s, **Medir CPU A/B** (média de 5 amostras), Turbo por foco integrado à F7, **INI Auto Reload** com detecção de alterações em disco e estimativa da resolução interna.
- **`[F2] → No Driver NVIDIA` ao vivo:** com o AION 2 aberto, aplica diretamente no perfil NVIDIA DRS preservando o `Engine.ini` intacto e mantendo `[F2]` e `[F8]` sincronizados.
- **Correção de crash ao aplicar em `[F2]` com o AION 2 aberto:** registra `sys.modules["astral_vision"]` a partir de `__main__` em `astral_vision.py`, evitando importação dupla e garantindo que `GameRunning` seja capturada corretamente pela TUI sem fechar o programa.

---

## v1.0.73 (30/12/2026)

- A release inclui `SHA256SUMS` para conferir as 47 DLLs do cache de referência. O catálogo é separado do ZIP e não inclui os binários NVIDIA.

---

## v1.0.72 (30/12/2026)

- O guia explica como consultar o modelo de Super Resolution no painel da NVIDIA e distinguir o preset solicitado no driver da execução de DLSS 5 Neural Rendering. Esta versão não altera DLLs nem presets.

---

## v1.0.71 (30/12/2026)

- **Troca de DLL mais segura com `AION2.exe` e `EpicWebHelper.exe`:** DLSS 4.5+ Swapper e AMD FSR Swapper conferem pelo caminho completo se `AION2.exe` ou o `EpicWebHelper.exe` da pasta do jogo (helper CEF em `Engine\\Binaries\\Win64`) ainda estão abertos e recusam a troca/restauração com mensagem clara. O `EpicWebHelper.exe` do Epic Games Launcher não bloqueia.
- A substituição e a restauração das DLLs esperam travas curtas (antivírus, helper encerrando) com nova tentativa antes de falhar.

---

## v1.0.70 (29/12/2026)

### Integração Driver NVIDIA + Unreal Engine 5.3 + AION 2 (DLSS 4.5 última versão)

- **Driver NVIDIA DRS + NGX OTA (`310.9.16.0` + Streamline `2.14.16.0`):** `nvidia_drs.py` passa a ativar automaticamente `Enable Streamline override` (`0x10E41E06`) junto dos overrides de DLSS-SR (`0x10E41E01`/`0x10E41DF3`, `A`–`O` / Recomendado) e DLSS-FG (`0x10E41E03`/`0x10E41DF1`), permitindo que o `sl.interposer.dll` do AION 2 carregue o pacote oficial NGX OTA mais recente do driver sem tocar na pasta do jogo. Inclui rollback transacional em sessão caso qualquer leitura pós-escrita divirja, fallback seguro para `aion2.exe` e detecção ao vivo da versão NGX OTA (`detect_ngx_ota_versions`).
- **Plugin Unreal Engine 5.3 (`[/Script/DLSS.DLSSSettings]` + CVars anti-ghosting):** `dlss_profiles.py`, `Ultra Realistic DLSS 310.6.txt` e `R5- RTX 5070 Ultra Smooth` agora configuram `[/Script/DLSS.DLSSSettings]` (`bEnableDLSSD3D12=True`, `bAllowOTAUpdate=True` e presets por modo `DLAAPreset=K`, `DLSSQualityPreset=K`, `DLSSBalancedPreset=K`, `DLSSPerformancePreset=M`, `DLSSUltraPerformancePreset=L` no modo Recomendado ou letra explícita `A`–`O`), além de `r.NGX.DLSS.DilateMotionVectors=1` e `r.NGX.DLSS.AutoExposure=1` e modelos `A`–`O` (`1`–`15`).
- **Compatibilidade nativa com o `Engine.ini` do AION 2:** `astral_vision.py` sincroniza a camada de upscaler também em `[/Script/Engine.RendererSettings]` (seção lida e gravada pelo próprio cliente AION 2 para `r.ngx.dlss.enable` e `r.fidelityfx.fsr.enabled`), além de `[SystemSettings]` e `[ConsoleVariables]`.

---

## v1.0.69 (29/12/2026)

- F2 → DLSS 4.5 inclui o perfil Recomendado, com seleção de K, M ou L conforme o modo de resolução e FG 2x inicial.
- O Astral reconhece o modelo Padrão de Frame Generation, verifica os valores aceitos pelo driver antes de salvar e usa o perfil identificado para o cliente AION 2.
- A troca pela última versão consulta o manifesto atualizado e evita substituir DLLs mais novas ou sem versão identificável.

---

## v1.0.68 (29/12/2026)

- Em F2, o bloco 4 mostra versões detectadas do cliente e dos componentes NVIDIA. Se faltar a DLL neural, permite baixá-la do RTX Remix para o cache, sem instalar arquivos no jogo.
- O Astral procura primeiro o perfil NVIDIA pelo caminho do cliente e verifica os valores NGX, Streamline e preset após a gravação. Se divergirem, tenta restaurar o estado anterior.
- F3 consulta módulos carregados em vez de listar arquivos da instalação. Sem acesso ao processo, o estado neural fica como “Não verificado”.

---

## v1.0.67 (29/12/2026)

### Distribuição portátil e atualização

- O ZIP portátil inclui instruções para conferir o assinante e a impressão digital do certificado usado no executável. Extraia a pasta completa antes de abrir o programa.
- O atualizador prioriza `AstralVision.zip` quando a release oferece os dois formatos. A tela de confirmação informa que a verificação SHA-256 depende da disponibilidade do hash.
- O build só substitui o ZIP anterior depois de concluir a compactação do novo pacote.
- Corrigido um erro ao fechar o aplicativo enquanto o monitor de foco ou o diagnóstico do Windows atualizava a interface.

---

## v1.0.65 (29/12/2026)

### Presets neurais do DLSS 5

- Em `[F2]`, o filtro `DLSS 5 Neural` separa a escolha do preset neural das opções de Super Resolution, Ray Reconstruction e Frame Generation.
- A interface indica quais métodos podem gravar a configuração e mostra `Não verificado` quando não há evidência suficiente. Gravar um preset não confirma sua ativação no AION 2.
- A restauração preserva o backup se não puder concluir. Se a gravação local falhar em `Ambos`, o Astral tenta reverter o perfil NVIDIA ao estado anterior à operação.

---

## v1.0.64 (29/12/2026)

### Documentação e sincronização

- **`README.md`, `CHANGELOG.md` e dicas internas (`TIPS`):** documentação atualizada de ponta a ponta para refletir o empacotamento oficial `AstralVision.zip` em modo **Nuitka `--mode=standalone`**, o fluxo de **auto-update OTA via ZIP** com barra de progresso, a aba **`DLSS / DLSS 4.5 / FSR [F2]`** separada por família (`Todos` | `DLSS 4.5` | `DLSS` | `FSR`), o **DLSS 4.5+ Swapper** visível por padrão (`Aplicar INI` vs `No Driver NVIDIA` vs `In-Game Replace 4.5+` com escopo) e o **AMD FSR 4.x Swapper** oficial opcional (`fsr_swapper.py`).
- **`updater.py` e `build.ps1`:** atualizados `DEFAULT_VERSION` (`1.0.64`) e cabeçalhos técnicos do build standalone.

---

## v1.0.63 (29/12/2026)

### Build, distribuição e segurança Windows

- **Migração de `--mode=onefile` para `--mode=standalone` em `AstralVision.zip`:** `build.ps1` e `.github/workflows/release.yml` passaram a empacotar a pasta `astral_vision.dist` assinada dentro de `AstralVision.zip` (publicando apenas o `.zip` na release), eliminando o stub autoextraível `%TEMP%\onefile_*` que causava falso-positivo heurístico (`Trojan:Win32/Wacatac.C!ml`) no Windows Defender e acelerando a inicialização do app sem alterar nenhuma política do Windows Security.

---

## v1.0.60 – v1.0.62 (29/12/2026)

### OTA via ZIP e DLSS 4.5+ Swapper

- **Auto-update OTA por pacote `.zip` (`updater.py`):** preferência automática pelo asset `AstralVision.zip`, validação `SHA-256`, extração protegida contra *Zip Slip*, conferência da assinatura Authenticode oficial (`C9DED1BED29518F899115B0DB13A5FE46A25DDEA`) no `AstralVision.exe`, sincronização completa para pasta estável `AstralVision` (com criação/atualização do atalho `AstralVision.lnk` quando aplicável) e reinicialização automática.
- **DLSS 4.5+ Swapper reativado por padrão em `[F2]`:** barra principal da aba `DLSS / DLSS 4.5 / FSR [F2]` passa a oferecer escolha direta entre **`Aplicar INI`**, **`No Driver NVIDIA`** (NVAPI/DRS no perfil oficial `aion2.exe`, sem tocar nos arquivos do jogo) e **`In-Game Replace 4.5+`** (com seletor de escopo `Upscaler + Frame Generation`, `Somente Upscaler` ou `Somente Frame Generation`, botão rápido `Replace última oficial`, validação MD5 + assinatura NVIDIA e backup `.dlsss`).

---

## v1.0.59 (28/12/2026)

### Separação de famílias de Upscaler e limpeza

- **Aba `DLSS / DLSS 4.5 / FSR [F2]` separada por família:** barra superior com filtros **`Todos` | `DLSS 4.5` | `DLSS` | `FSR`**, isolando presets/modelos **DLSS 4.5 Transformer (`J`/`K`/`L`/`M`)**, **DLSS Clássico CNN (`A`–`F`, incluindo `dlss_cnn_dlaa` e `dlss_cnn_quality`)** e **AMD FSR 3.1 / FSR 4.x (`fsr4_balanced`, `fsr4_perf`, FI 2x e híbrido FSR + DLSS FG 2x–6x)**.
- **Remoção completa de opções experimentais de DLSS 5 / Live Flow:** removidos presets, overrides experimentais e módulos de overlay/DLSS 5, mantendo o código enxuto e focado apenas em integrações reais suportadas pela UE 5.3 / driver NVIDIA / SDKs oficiais.

---

## v1.0.58 (28/12/2026)

### AMD FSR 4.x Swapper oficial opcional

- **`fsr_swapper.py` + `test_fsr_swapper.py`:** atualização opcional das DLLs `amd_fidelityfx_upscaler_dx12.dll` e `amd_fidelityfx_framegeneration_dx12.dll` a partir dos binários assinados oficiais `GPUOpen-LibrariesAndSDKs/FidelityFX-SDK` (`v2.4.0` — FSR `4.1.2` / FG `4.0.0`), com verificação Authenticode da AMD, backup `.fsrbak` e restauração com 1 clique (exibido ao ativar *Mostrar opções duplicadas / experimentais* em `Opções [F1]`).

---

## v1.0.57 (28/12/2026)

### Barra de progresso OTA e reinício confiável

- **`UpdateProgressScreen` e `apply_update.ps1`:** tela modal com barra de progresso em tempo real durante download e verificação da release OTA, espera pelos PIDs filho e pai antes da cópia, log diagnóstico em `%LOCALAPPDATA%\AstralVision\updates\update.log` e reabertura confiável em novo console (`CREATE_NEW_CONSOLE | CREATE_NEW_PROCESS_GROUP`).

---

## Revisão de segurança e dos perfis — v1.0.56 (27/12/2026)

Revisão feita em cima do `0498e2e` e atualizada com o `main` até `2ead09b` (DLSS 5 NR no driver e Live Flow),
sem alterar nada dessas duas novidades. Tudo abaixo está no branch `fix/revisao-seguranca-e-perfis`.
Nenhum valor efetivo de perfil mudou: o que a engine lia antes continua igual.

### Corrigido

- **Guarda de "jogo fechado" com lista única de processos.** `astral_vision.GAME_PROCESSES` agora deriva de
  `windows_optimizer.GAME_EXES` (+ `aion.exe`). Antes eram duas listas diferentes: o Monitor de Foco conhecia
  `AION2-Win64-Shipping*.exe`, mas a trava que impede gravar com o jogo aberto não.
- **Chaves repetidas na mesma seção em 36 `Engine.ini`** (688 linhas removidas). Nas variantes *Lumen OFF* dos
  perfis 1–4, `r.Lumen.Reflections.Temporal` e `r.Lumen.DiffuseIndirect.SSAO` apareciam duas vezes com `0` e
  depois `1`; `r.GenerateMeshDistanceFields`/`r.GenerateLandscapeGIData` com `0` e `false`. A engine usa a
  última ocorrência, então ficou só ela. **Atenção:** isso quer dizer que nas variantes "Lumen OFF" o valor
  que vale é `1` nessas duas chaves; se a intenção era `0`, é só trocar (agora há uma linha só por seção).
- **`Experimental Movement.txt` (opção M):** removidas as 6 chaves `bAllowMovementWhileCasting`,
  `bCancelMovementOnSkillCast`, `bCancelCastingOnMovement`, `bEnableAnimationLock`, `bPrioritizeMovementInput`
  e `bResumeMovementAfterCasting`. Não existem na Unreal nem no catálogo extraído do cliente
  (`docs/AION2_UE53_CVARS.md`); não faziam nada e davam a impressão de alterar regra de combate.
- **Backups `-auto` sem limite.** O jogo regrava o `Engine.ini` a cada sessão, então toda instalação criava
  mais uma cópia e nenhuma era apagada. Agora ficam as 10 mais recentes (`AUTO_BACKUP_KEEP`). Backups manuais
  (tecla B) e o `Engine.ini.original.bak` nunca são apagados.
- **Teste da TUI falhava ao acaso** (3 de 5 execuções no `main`, sem alteração nenhuma): `pilot.pause()` sem
  tempo não esperava a fila de mensagens do Textual. As pausas do teste passaram a 0,2 s (8 de 8 passando).

### Segurança

- **Troca de DLLs (DLSS Swapper) oculta por padrão.** É a única função que grava na pasta de instalação do
  jogo, com risco de sinalização pelo NCGuard. O bloco "3. Trocar DLLs" da aba DLSS/FSR [F2] só aparece com o
  switch de opções avançadas ligado, e "Aplicar Upscaler + FG" não oferece a troca sem ele. A dica do app
  dizia "Não trocamos DLLs"; o texto foi ajustado para o que o programa faz hoje.
- **Desligar HVCI e mitigações Spectre/Meltdown virou opt-in na TUI** (switches começam desligados). O ganho
  citado vale para Xeon Haswell sem MBEC; em CPU atual é perto de zero e o custo de segurança é o mesmo.
  A CLI não mudou (`--win-apply` com `--keep-hvci` / `--keep-mitigations`).
- **PowerShell, powercfg, schtasks e bcdedit pelo caminho completo de `System32`** em `dlss_swapper.py` e
  `windows_optimizer.py`. O .exe roda elevado; chamar pelo nome deixava o Windows procurar primeiro na pasta
  atual e no PATH. O `astral_vision.run_powershell` e o `updater` já faziam certo.
- **CI roda os testes antes de compilar.** Cada push no `main` publica uma release que os clientes instalam
  sozinhos; antes isso acontecia sem executar teste nenhum.

### Adicionado

- `test_profile_lint.py`: falha se algum `Engine.ini` tiver chave repetida na mesma seção ou se as chaves
  inventadas voltarem aos arquivos de opção. Os testes existentes cobriam só o Python, não o conteúdo.
- Teste do limite de backups automáticos em `test_backup_names.py`.

### Não feito (precisa de decisão ou de medição em jogo)

Segurança / distribuição:

1. **`--windows-uac-admin` no build.** O programa inteiro roda como administrador só para editar um INI em
   `%LOCALAPPDATA%`. O código já sabe elevar sob demanda (`run_elevated_action`); falta tirar a flag do
   Nuitka e testar o .exe (Monitor de Foco, tarefa agendada, DRS).
2. **Monitor de Foco:** a tarefa agendada com `RunLevel Highest` aponta para
   `%LOCALAPPDATA%\AstralVision\AstralVision.exe`, pasta gravável pelo usuário. Qualquer processo comum pode
   trocar esse arquivo e ganhar admin no próximo logon. O `apply_update.ps1` do updater tem o mesmo problema
   (script e .exe verificados e depois executados a partir de pasta gravável).
3. **Release a cada push no `main`** com chave de assinatura nos Secrets: conta comprometida = código admin em
   todos os clientes no próximo OTA. Sugestão: publicar só por tag e fixar as actions por SHA.
4. **Certificado autoassinado na loja Root do usuário.** Alternativas: SignPath (grátis para open source) ou
   Azure Trusted Signing.
5. **Perfil NVIDIA (DRS) sem backup nem desfazer.** `set_aion2_dlss_profile` grava sem guardar o valor
   anterior e "Desinstalar tudo" não restaura o driver. O Monitor de Foco também regrava o perfil **base**
   (global) do driver a cada alt-tab; poderia gravar uma vez no perfil do `aion2.exe`.
6. **Chave IFEO `PerfOptions` para `AION2.exe`:** inofensiva, mas IFEO em executável protegido por anti-cheat
   chama atenção. Vale avaliar se o ganho de prioridade compensa.

Conteúdo dos perfis (afirmações de memória da UE 5.3; conferir contra o binário antes de mexer):

7. **Quatro seções com as mesmas chaves** nos perfis 1–7. CVar solta só é lida de `[SystemSettings]` e
   `[ConsoleVariables]`; `[/Script/Engine.Engine]` e `[/Script/Engine.RendererSettings]` ignoram `r.*` que não
   seja propriedade da classe. Dá para cortar ~75% dos arquivos.
8. **`r.D3D12.PSO.DriverOptimizedDiskCache`** (8 arquivos): o nome na engine é sem o `r.`
   (`D3D12.PSO.DriverOptimizedDiskCache`, como já está em `Experimental Shader Compile.txt`). Do jeito atual
   é linha morta. Não troquei porque ativar o cache de verdade muda o comportamento e não foi medido.
   `r.PoolSizeVRAMPercentage` no R5 também não é CVar (é chave de `[TextureStreaming]`).
9. **CVars de outras versões** nos 44 perfis clássicos: `r.TSR.Resurrection*`,
   `r.TSR.ShadingRejection.SampleCount/TileOverscan`, `r.TSR.Velocity.WeightClamping*` (5.4+),
   `r.TemporalAA.UseMobileConfig`, `r.TemporalAASharpen`, `CompositeCore.ApplyFXAA`. O Potato (Reddit) usa
   nomes de UE4 (`r.EffectsQuality`, `r.SSAO`, `r.ParticleLODBias`, `r.TextureQualityReduction`).
10. **Otimizações desligadas** em 44 perfis: `r.Shadow.Virtual.UseHZB=0`, `r.Shadow.Virtual.NonNanite.UseHZB=0`,
    `r.LumenScene.ParallelUpdate=0`, `r.Nanite.FastVisBufferClear=0`. Tendem a custar FPS; pedem teste A/B.
11. **Flags que dependem de shader cozinhado:** `r.VelocityOutputPass`, `r.BasePassOutputsVelocity`,
    `r.GenerateMeshDistanceFields`. Em build Shipping são ignoradas na melhor hipótese.
12. **`r.OneFrameThreadLag=0` no perfil W e na opção L.** Amarra game thread e render thread, que é onde o
    PvP em massa engasga; com Reflex ligado é desnecessário (o LI já usa `1`).
13. **`r.PSOPrecache.ProxyCreationWhenPSOReady=1`** (R5, LI, opção Z): segura o objeto até o PSO compilar.
    Pode esconder efeito de combate por alguns frames (há o relato do Ludra nas dicas).
14. **`r.Tonemapper.Sharpen=1.0`** em 25 perfis junto de DLSS K/M gera halo. A camada FSR zera o sharpen; a
    camada DLSS não.

Manutenção:

15. Os 44 INIs dos perfis 1–5 são a combinação TAA/TSR × sombras × nuvens × Lumen copiada à mão. O `overlay`
    que já existe poderia compor base + fragmentos; os conflitos corrigidos acima nasceram dessa cópia.
16. Aviso "mudou fora do programa" fica permanente porque o jogo regrava o arquivo sem os comentários e o
    hash nunca bate. Comparar por seção/chave/valor resolveria.
17. Escolher upscaler também força DX12, `s.AsyncLoadingThreadEnabled` e VSync OFF, e duplica tudo em
    `[SystemSettings]` e `[ConsoleVariables]`.
18. `updater.DEFAULT_VERSION` fixo em `1.0.51` com a tag já em `v1.0.52`; `_find_aion2_exe_path` com drives
    fixos enquanto `dlss_swapper.find_game_root` já lê as bibliotecas da Steam.
19. Nenhum ganho é medido (quase todo `.txt` diz "no measured FPS gain"). Um roteiro fixo com
    PresentMon/CapFrameX e 1% low resolveria os itens 10, 12, 13 e 14 com dado.

### Validação

- `python -m unittest`: 117 testes (111 antes do merge com o `main`), todos passando, incluindo os da TUI com `textual==8.2.8` (Python 3.12).
- **Não testado:** build do .exe pelo Nuitka, o workflow no GitHub Actions (Python 3.14) e o efeito em jogo.
