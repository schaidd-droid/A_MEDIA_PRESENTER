# A Media Presenter

Studio de mídia para apresentações ao vivo, no estilo vMix: **Preview (PVW)**,
**Program (PGM)** e saída para **telão**, com motor de vídeo MPV.

Projeto pessoal, em evolução constante — feito para o uso real em palco/igreja/
eventos, não é um produto comercial acabado.

## Recursos principais

- **Transição PVW → PGM estilo vMix/OBS** (v3.0.0 — compositor permanente):
  - PGM e PVW vivem como texturas na placa de vídeo (render API do
    libmpv) e um shader mistura os dois a cada quadro da tela —
    não existe "modo transição", igual ao vMix/OBS. Sem overlay,
    sem decodificação paralela e sem seek no fim: ao completar,
    os decks trocam de papel;
  - **FADE** com alpha linear (como o Fade do OBS), **DIP** pelo
    preto, **CUT** e **FTB** (fade to black), para qualquer
    combinação (imagem ↔ imagem, imagem ↔ vídeo, vídeo ↔ vídeo,
    slides/PDF);
  - **fader manual horizontal** sob os monitores: arrastar mistura ao vivo,
    soltar depois da metade completa a transição, antes volta sem cortar;
  - o **telão desenha a mesma imagem composta** do PGM (sem segundo
    player, sem sincronização de relógio);
  - áudio em crossfade acompanhando a transição;
  - vídeos/fotos de celular (rotação no metadado/EXIF) entram em pé
    na transição, sem quadro deitado;
  - **fallback automático**: se a render API/OpenGL falhar na
    máquina, o programa volta sozinho ao comportamento da v2.1.0.
    Para desligar o compositor manualmente: `"compositor": false`
    dentro de `"operador"` no `config.json`
    (Documentos/A_Media_Presenter), ou `--sem-compositor`.
- **Playlist** com miniaturas e duração, marcas IN/OUT, auto-next e loop.
- **Inputs** numerados (tiles estilo vMix) com envio rápido para PVW/PGM.
- **Modo PPT**: slides/PDF em sequência com fade entre páginas.
- **Telão**: saída em outro monitor, com formato configurável (SRC/WS/4:3/Stretch).
- **Câmeras** (webcam/captura) como entrada, com recorte e overlay.
- **Legendas** para o telão e transcrição offline opcional (Vosk).
- **Download** de vídeos públicos (YouTube, Vimeo, TikTok etc.) via yt-dlp
  (módulo da playlist).
- **Cronômetro/relógio** de apresentador do studio (overlay nos decks).
- **Presenter solo** (v3.1.0): os programas embutidos Cronômetro e
  Download (páginas independentes) foram removidos — só o Studio.
- **PVW vivo** (v3.1.0): o vídeo do Preview toca continuamente
  (mudo, em loop entre as marcas IN/OUT), como input vivo do vMix,
  para o TAKE não engasgar nos primeiros quadros. Pausar o PVW
  manualmente continua valendo; desliga com `"pvw_vivo": false`
  em `"operador"` no `config.json`.
- **Mistura à prova de estado herdado** (v3.2.4): a sonda da
  v3.2.3 provou onde estava o preto — lados com imagem
  (PGM 69% · PVW 46%), composta 0%: o libmpv entregava os
  vídeos, mas o passe de mistura desenhava preto sem erro,
  por depender de estado GL capturado/herdado (atributos num
  VAO e estado que o libmpv não restaura ao renderizar os
  decks). Agora cada desenho da mistura re-especifica tudo
  do zero (estado, samplers, buffers, uniforms, atributos
  sem VAO), com autoteste de cores conhecidas na abertura e
  linha de prova do mix no DIAG. A rede anti-preto também
  passou a disparar com um deck só tocando (PGM com imagem +
  composta preta), e a sonda ficou limpa (toImage, sem spam
  de erro repetido no DIAG).
- **Rede anti-preto + sonda consertada** (v3.2.3): a sonda de
  luminância do DIAG media de verdade (a chamada antiga ao
  glReadPixels era inválida no PySide6) e qualquer erro GL
  aparece nomeado no DIAG/`compositor.log` (status dos FBOs,
  log do shader, funções que o libmpv pediu e não recebeu).
  Se, com vídeo tocando nos dois decks, a imagem ficar preta
  por mais de ~2,5 s, o programa cai sozinho para o motor
  clássico com aviso — nunca sem imagem no ar.
- **Imagem nos monitores** (v3.2.2): com o compositor ligado, os
  monitores PVW/PGM ficavam pretos — o desenho de apresentação ia
  para o framebuffer errado (o QOpenGLWidget exibe o FBO próprio).
  Corrigido, com filtros de textura explícitos e sonda de
  luminância das texturas no DIAG.
- **Compositor liga de verdade** (v3.2.1): corrigido o callback
  `get_proc_address` passado ao libmpv (precisava ser CFUNCTYPE);
  sem isso o programa caía sempre para o motor clássico.
- **Fade sem demora/desbotamento** (v3.2.0): a barra Fade nunca
  fica em zero (mínimo 100 ms; config antiga com 0 volta p/ 500 ms
  ao abrir, com a UI mostrando o valor real). Os dois lados do
  compositor ficam sempre quentes, o relógio do fade começa no
  primeiro quadro apresentado e o TAKE não mistura para textura
  fria/preta. Fallback p/ o caminho clássico nunca é silencioso:
  aviso persistente na barra de status com o motivo.
- **Diagnóstico do fade** (botão **DIAG** no topo): motor ativo ou
  fallback (e o motivo, com botão p/ tentar o compositor de novo),
  hwdec de cada deck, render ms/frame, duração configurada ×
  efetiva, clique→primeiro quadro, tempo total e os intervalos
  dos 10 primeiros quadros da última transição — fotografável e
  copiável. Logs em `Documentos/A_Media_Presenter/transicoes.log`
  e `compositor.log`.
- **Assistente de IA local** opcional (Ollama).
- Medidores de áudio (VU), projetos salvos em JSON e autosave de emergência.
- **Configurações do operador persistem** entre aberturas (modo e duração
  da transição, volumes, formato do telão, auto próximo/loop etc.).

## Baixar a build pronta (Windows)

1. Abra a aba **Actions** deste repositório no GitHub.
2. Clique na execução mais recente de **Build Windows app** com sucesso.
3. Desça até a seção **Artifacts** e baixe **A_Media_Presenter_windows**.
4. Extraia o zip e abra **A_Media_Presenter.exe**.
   - Na primeira vez o Windows SmartScreen pode avisar: clique em
     **Mais informações → Executar assim mesmo**.
   - A build já inclui libmpv, ffmpeg e yt-dlp — não precisa instalar nada.
   - A logo e o ícone já vão empacotados. Se quiser trocar a logo do topo,
     coloque um `a_media_presenter_logo.png` ao lado do `.exe`.

## Rodar do código-fonte (Windows)

Pré-requisitos: Python 3.12 e a **libmpv** de desenvolvimento.

```powershell
git clone <url-deste-repositorio>
cd A_MEDIA_PRESENTER
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python A_Media_Presenter.py
```

- **libmpv**: baixe o pacote `mpv-dev-x86_64-*.7z` mais recente em
  [shinchiro/mpv-winbuild-cmake](https://github.com/shinchiro/mpv-winbuild-cmake/releases),
  extraia e coloque a **`libmpv-2.dll`** na mesma pasta do
  `A_Media_Presenter.py` (o programa também procura em
  `Documentos\A_Media_Presenter` e em pastas comuns do mpv).
- **ffmpeg**: recomendado no PATH (miniaturas, VU e junção de downloads).
  Sem ele o programa abre, mas perde esses recursos.
- **yt-dlp**: para o download da playlist — `pip install -U yt-dlp`
  ou o `yt-dlp.exe` ao lado do programa.
- Recursos opcionais: `pip install ollama` (IA local) e
  `pip install vosk` (legendas automáticas, requer modelo do Vosk).

Verificação rápida da versão (sem abrir a interface):

```powershell
python A_Media_Presenter.py --versao
```

## Atalhos principais

| Tecla | Ação |
|---|---|
| Enter | TAKE (ou carrega no PVW) |
| C | CUT |
| Espaço | Play/pause do PGM |
| B | FTB (fade to black) |
| P | Modo PPT |
| F11 | PGM em tela cheia |
| Esc | Sai de tela cheia / cancela |
| Ctrl+O | Adicionar mídias |
| Ctrl+S | Salvar projeto |
| Ctrl+L | Abrir projeto |
| Setas / PgUp / PgDn | Navegar na playlist |
| Delete | Remover item selecionado |
| Ctrl+1…9 | Input → PVW |
| Ctrl+Shift+1…9 | Input → PGM |
| Ctrl+Shift+Espaço | Cronômetro play/pause |
| Ctrl+Shift+R | Zerar cronômetro |

## Estrutura

O programa é um único arquivo, `A_Media_Presenter.py` (PySide6 + python-mpv).
A build do Windows é gerada pelo GitHub Actions
(`.github/workflows/build-windows.yml`) com PyInstaller.
