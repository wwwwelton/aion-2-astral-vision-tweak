# Changelog

## Revisão de segurança e dos perfis (27/12/2026)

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
