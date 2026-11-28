# AION 2 Astral Vision Tweak

Instalador de terminal para aplicar os perfis do mod [Astral Vision](https://www.nexusmods.com/aion2/mods/3) no **AION 2 Global da Steam**. Ele grava o perfil e as opções escolhidas no `Engine.ini` do jogo e mantém backups para você poder voltar atrás.

## Baixar

**[Baixar o AstralVision.exe](https://github.com/wwwwelton/aion-2-astral-vision-tweak/releases/latest/download/AstralVision.exe)** (versão mais recente)

As versões anteriores estão em [Releases](https://github.com/wwwwelton/aion-2-astral-vision-tweak/releases). Não é preciso instalar Python nem baixar os perfis: tudo já está dentro do `.exe`.

## Como usar

1. **Feche o jogo.** Com o `AION2.exe` aberto, o programa bloqueia qualquer alteração no `Engine.ini`.
2. Abra o `AstralVision.exe`. Se o SmartScreen avisar, clique em **Mais informações** e depois em **Executar assim mesmo**. O aviso aparece porque o `.exe` usa um certificado autoassinado, sem reputação no Windows.
3. Na primeira execução, o programa cria o `Engine.ini.original.bak` e pergunta sobre o certificado. Veja [Assinatura](#assinatura) antes de responder; se preferir, escolha **Agora não**, pois o programa funciona do mesmo jeito.
4. Pressione uma tecla de `1` a `6` para instalar um perfil e escolha a variante, quando houver. Só um perfil fica instalado por vez: instalar outro substitui o atual.
5. Marque as opções extras que quiser e abra o jogo pela Steam.

Use as setas e Enter, ou as teclas abaixo:

| Tecla | Ação |
|---|---|
| `1` a `6` | Instala um perfil. Na tecla do perfil já instalado, troca a variante (ou reinstala, no 6) ou desinstala |
| `A` `E` `L` | Additions: melhorar iluminação, remover efeitos de skills e reduzir latência |
| `G` | FSR Frame Generation |
| `F` | FSR, DLSS e XeSS otimizados |
| `S` | Reduce Stutters |
| `V` | VSync desligado |
| `T` | Distance View Low: menos distância de desenho e de detalhe |
| `X` | Experimental: menos travadas e texturas mais nítidas, usando mais memória |
| `P` | Marca ou desmarca o `Engine.ini` como somente leitura |
| `U` | Desinstala tudo e restaura o `Engine.ini` original |
| `B` / `R` | Cria um backup / restaura um backup |
| `C` | Assinatura e certificado do `.exe` |
| `D` | Dicas do mod |
| `Q` | Sair |

### Perfis

| Perfil | Resumo |
|---|---|
| 1. Very Low | Denoisers e SSR desativados |
| 2. Default | Sombras e reflexos estáveis |
| 3. Normal | Mais sombras e AO melhor; Sharp Shadows do Astral Vision e Volumetric Clouds opcionais |
| 4. High | Nanite ativado contra pop-in em GPUs modernas; reduz o desempenho em placas antigas |
| 5. Very High | Lumen e Nanite ativados, com todas as otimizações de nitidez |
| 6. Clear Visuals | Só remove profundidade de campo, granulação, aberração cromática e motion blur; o resto fica como o jogo traz |

O menu **Dicas** traz as variantes, as configurações recomendadas no jogo, o que fazer se a imagem ficar nítida demais ou você perder FPS, e o link do [SCSKiller](https://github.com/BlueHeisenberg/SCSKiller), que compila os shaders antes de jogar e deixa o jogo mais fluido. Se usá-lo, não ative o gravador dele no AION 2: ele coloca uma DLL na pasta do jogo, e o próprio SCSKiller avisa que isso pode dar ban em jogos com anti-cheat.

### Steam Launch Options

O mod recomenda as opções abaixo, que você precisa colar manualmente em **Steam > AION 2 > Propriedades > Geral > Opções de inicialização**:

```text
-xgeshadercompile -nothreadtimeout
```

### VSync, Distance View Low e experimental

São opções separadas: só entram no `Engine.ini` se você as marcar, e valem mais que os perfis e que os ajustes do jogo.

- **VSync desligado** (`V`) grava `r.VSync=0` e `RHI.SyncInterval=0`.
- **Distance View Low** (`T`) reduz a distância de desenho e de detalhe de players, mobs, objetos, vegetação, terreno, sombras, luzes e decalques. As chaves estão em [Distance View Low.txt](Distance%20View%20Low.txt). Mobs e players aparecem mais perto. Não há confirmação de quais dessas chaves o AION 2 respeita.
- **Experimental** (`X`) troca memória por menos travadas e mais nitidez. Recomendado com 8 GB de VRAM ou mais. Todas as chaves constam na [referência de variáveis de console da Epic](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-console-variables-reference), mas nenhuma está confirmada para o AION 2 (Unreal Engine 5.3.2):

| Chave | Efeito |
|---|---|
| `r.CreateShadersOnLoad=1` | Cria os shaders ao carregar, e não no primeiro uso. A Epic diz que pode reduzir travadas e usa mais memória. O gerador de configurações do [NotMeter](https://notmeter.com/optimization.html) para o AION 2 também usa |
| `D3D12.PSOPrecache.KeepLowLevel=1` | Mantém na memória os PSOs pré-compilados do D3D12. A Epic diz que usa mais memória e reduz travadas ([PSO precaching](https://dev.epicgames.com/documentation/unreal-engine/pso-precaching-for-unreal-engine)) |
| `gc.TimeBetweenPurgingPendingKillObjects=120` | Espera 120 s entre as limpezas de objetos, em vez de 61,1 s: menos picos, mais memória retida. O NotMeter usa 120 como base |
| `r.MaxAnisotropy=16` | Filtro anisotrópico 16x: texturas mais nítidas em ângulo, com custo pequeno de GPU |

### Memória da GPU

O programa lê a memória dedicada da GPU pelo DXGI, que já vem no Windows, sem programa ou arquivo extra, e escolhe a placa com mais memória dedicada: a integrada, que informa pouca, não conta. Em todo perfil ou opção que instala, grava `r.Streaming.PoolSize` (pool de texturas), `r.Streaming.MaxTempMemoryAllowed` (memória temporária do streaming) e `r.Streaming.LimitPoolSizeToVRAM=1`. Esses valores vencem os pools fixos de um perfil ou opção, como o `r.Streaming.PoolSize=768` do Reduce Stutters. A linha **GPU** da tela principal mostra a placa e o pool escolhido.

| VRAM | Pool de texturas | Memória temporária |
|---|---|---|
| 15 GB ou mais | 6144 MB | 768 MB |
| 11 a 15 GB | 4096 MB | 512 MB |
| 7 a 11 GB | 3500 MB | 448 MB |
| 5 a 7 GB | 2600 MB | 320 MB |
| 3 a 5 GB | 1800 MB | 256 MB |
| menos de 3 GB | 1400 MB | 256 MB |

Os pools são os limites por VRAM do [gerador de configurações do NotMeter](https://notmeter.com/optimization.html) para o AION 2, e a memória temporária é um oitavo do pool, em múltiplos de 64, de 256 a 1024. A Epic documenta as três chaves na [referência de variáveis de console](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-console-variables-reference) e na [configuração do streaming de texturas](https://dev.epicgames.com/documentation/unreal-engine/texture-streaming-configuration-in-unreal-engine). Cada faixa começa 1 GB abaixo do valor da etiqueta, porque o DXGI informa menos que ela: a RTX 5070 de 12 GB informa 11943 MB. Se o DXGI falhar, nada é gravado e valem os valores do perfil. A NCSOFT não tem posição oficial sobre o jogo respeitar essas chaves.

## Backups e somente leitura

Os arquivos ficam em `%LOCALAPPDATA%\AION2\Saved_Steam\Config\Windows`:

| Arquivo | Conteúdo |
|---|---|
| `Engine.ini` | Configuração usada pelo jogo |
| `Engine.ini.original.bak` | Cópia feita na primeira execução, base de cada instalação |
| `Engine.ini.backup-*` | Backups criados com a tecla `B` ou automaticamente (`-auto`), quando o arquivo mudou fora do programa |
| `Engine.ini.astralvision.json` | O que está instalado |

O perfil é mesclado ao arquivo: as seções que o jogo grava, como `[Core.System]`, e a escolha de upscaler são mantidas. Outras mudanças feitas pelo jogo depois do primeiro backup não entram numa nova instalação, mas ficam salvas na cópia `-auto`.

A página do mod orienta marcar o `Engine.ini` como somente leitura, para o jogo não regravá-lo. Nesse caso o jogo também não consegue salvar mudanças de upscaler ou de Frame Generation; se isso acontecer, desmarque com a tecla `P`, mude no jogo e marque de novo.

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

O programa usa apenas a biblioteca padrão do Windows/Python, sem necessidade de `pip install`:

```powershell
python astral_vision.py
```
## Compilar

São necessários Windows, Python 3.14, PowerShell 7 e o Visual Studio Build Tools com C++:

```powershell
./build.ps1
```

O script cria um ambiente isolado em `%LOCALAPPDATA%\AstralVisionBuild`, compila com o Nuitka em modo onefile e assina o `AstralVision.exe` com carimbo de tempo da DigiCert. Para usar outro certificado local, informe `-CertThumbprint`.

O `.exe` é um arquivo só: os perfis (`1-` a `6-`), os arquivos de opção `.txt` e o certificado público vão embutidos pelo `build.ps1`, sem DLL nem pasta ao lado. O build falha se faltar um desses arquivos.

Cada push na branch `main` gera automaticamente uma nova release `v1.0.N` pelo workflow [release.yml](.github/workflows/release.yml), compilando e assinando com o certificado fixo dos Secrets do repositório.

## Avisos

- Os perfis e as opções são do mod [Astral Vision](https://www.nexusmods.com/aion2/mods/3), de seu respectivo autor.
- Este projeto não é oficial nem afiliado à NCSOFT. Não encontramos uma posição oficial sobre o uso de `Engine.ini` modificado com o anti-cheat do jogo: use por sua conta e risco.
