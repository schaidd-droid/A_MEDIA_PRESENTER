# -*- coding: utf-8 -*-
"""
A Media Presenter
Studio de mídia com MPV (PVW | Controles | PGM | TELÃO)

v3.2.4 — Passe de mistura à prova de estado herdado (DIAG v3.2.3):
- A sonda da v3.2.3 localizou o preto: luminância PGM 69% ·
  PVW 46% · composta 0% — os vídeos CHEGAM nas texturas dos
  decks (libmpv/hwdec saudáveis), mas o passe de mistura
  desenhava preto sem erro GL. Causa: o desenho dependia de
  estado GL capturado/herdado — atributos capturados uma vez
  num VAO (que não é compartilhável entre contextos e o
  libmpv troca o VAO/atributos do contexto ao renderizar os
  decks) e estado que o libmpv não promete restaurar
  (sampler object com filtro de mipmap → textura do FBO sem
  mipmaps amostra preto; draw buffer GL_NONE; alpha
  test/rasterizer discard/logic op). Tudo apaga o quad em
  silêncio, sem glGetError.
- Correção: cada desenho do mix re-especifica tudo do zero —
  estado limpo completo, samplers desligados, draw/read
  buffer no attachment 0, parâmetros LINEAR/clamp/nivel 0
  nas texturas-fonte, uniforms 1i/1f explícitos e atributos
  re-especificados no VAO padrão (sem VAO), igual ao overlay
  do fader clássico. Autoteste na inicialização (A=vermelho,
  B=verde → luminância da composta) + linha "mix:" no DIAG
  com programa/locations/pesos/viewport/erro pós-draw provam
  o passe na máquina do Alan.
- Watchdog anti-preto ampliado: dispara também com um deck
  só tocando quando o lado tem imagem e a composta está
  preta (caso real: PGM tocando, PVW pausado — a v3.2.3
  exigia os dois tocando e nunca disparou). Vídeo preto
  legítimo no PGM não dispara.
- Sonda limpa: toImage() como caminho único (o glReadPixels
  do PySide6 rejeita o endereço ctypes e inundava o DIAG com
  o mesmo erro, expulsando erros GL reais). getProcAddress
  NULL vira informativo (funções opcionais que o libmpv
  sonda e o Qt não expõe), fora da lista de erros.

v3.2.3 — Sonda de imagem consertada + rede anti-preto (DIAG v3.2.2):
- A sonda de luminância retornava "não medido" em tudo: o
  glReadPixels do PySide6 exige o endereço do buffer como 7º
  argumento e devolve None; a chamada antiga (6 args) lançava
  TypeError engolido. Agora lê com buffer ctypes (fallback
  toImage), still é medido da própria imagem, e qualquer falha
  aparece nomeada no DIAG — nunca "não medido" mudo.
- Instrumentação GL completa no DIAG/compositor.log: erros
  glGetError por etapa, status de cada FBO
  (glCheckFramebufferStatus), log de compilação/link do shader,
  nomes que o libmpv pediu ao getProcAddress e voltaram NULL,
  perfil/versão do contexto e maior intervalo entre quadros
  (com horário) — o pico de 238 ms do DIAG fica rastreável.
- Rede de segurança anti-preto: com vídeo TOCANDO nos dois
  decks e luminância ~0 nos dois lados E na composta por mais
  de ~2,5 s contínuos, cai sozinho p/ o motor clássico com
  aviso persistente ("imagem preta no compositor") — nunca
  sem imagem no ar. "Tentar compositor" continua p/ retry.
- Contexto GL explicitamente CompatibilityProfile (shaders
  GLSL 1.10 + libmpv), FBO sem mipmap explícito, leitura de
  hwdec no housekeeping a cada 2 s (era a cada 80 ms:
  propriedade síncrona do mpv no caminho dos quadros).

v3.2.2 — Monitores pretos com o compositor ligado (DIAG do Alan):
- Compositor ligou na v3.2.1 (render 1,4 ms/frame, transição
  sem quadros atrasados), mas PVW/PGM ficavam PRETOS ao carregar
  os vídeos. Causa principal: após desenhar na textura composta,
  mix_fbo.release() liga o framebuffer 0 e o desenho de
  apresentação ia para lá — o QOpenGLWidget exibe o FBO próprio
  dele (defaultFramebufferObject), que ficava preto. Agora a
  apresentação religa o FBO do widget (PGM, PVW e telão).
- Blindagens do mesmo sintoma (tela preta com render contando):
  filtros LINEAR/clamp explícitos nas texturas dos FBOs (min
  filter de mipmap sem mipmaps amostra preto), locations de
  atributo conferidas pós-link (pos sem dados = quad degenerado),
  e programa/VAO dos widgets de textura destruídos quando o
  contexto GL é recriado.
- DIAG ganha sonda de imagem: luminância média das texturas
  PGM/PVW/composta, separando "mpv entrega preto" de "shader ou
  apresentação mostra preto".

v3.2.1 — Hotfix: o compositor nunca ligava (DIAG do Alan):
- Causa: o get_proc_address passado ao MpvRenderContext era uma
  função Python pura, mas o campo da struct MpvOpenGLInitParams
  é CFUNCTYPE — o python-mpv recusava com "TypeError: expected
  CFunctionType instance, got function" e o programa caía para o
  motor clássico (demora/desbotamento) em todo TAKE. Agora a
  função é envolvida em mpv.MpvGlGetProcAddressFn e a referência
  fica viva enquanto o render context existir.
- DIAG: estado dos decks como "sem mídia/pausado/tocando" em vez
  de True/False.

v3.2.0 — Fade sem demora de 2–3 s nem perda de cor no início:
- ITEM Nº 1 (evidência do Alan: "barra de fade está em zero"):
  o slider permitia 0 e a persistência salvava/restaurava o 0.
  FADE/DIP agora nunca tem duração 0: slider mínimo 100 ms,
  config salva 0/inválida migra p/ 500 ms ao abrir (UI mostra o
  valor real), e todos os caminhos clampam a duração efetiva.
  DIAG/log registram duração configurada × efetivamente usada.
- Causa provável do sintoma (demora + vídeo que sai desbotando):
  o aquecimento do PVW bloqueava a GUI por até ~2 s e PAUSAVA o
  PVW vivo (que nunca religava); no TAKE o PVW acordava com
  seek+play e a mistura ia para uma textura ainda preta/fria —
  o vídeo que sai escurecia/perdia a cor até o outro assumir.
  warm_buffer agora é não-bloqueante e nunca pausa; o PVW vivo
  religa sozinho se algo o pausar (pausa manual continua valendo).
- Compositor permanente de verdade: os dois lados renderizam
  sempre (meia taxa em repouso p/ lado pausado, nunca frio),
  FBOs/shader/uniforms pré-alocados, still sobe p/ textura ao
  carregar, e o relógio do fade só começa no primeiro quadro
  composto APRESENTADO (t=0 garantido; setup não adianta o t).
- TAKE espera o lado PVW estar quente/renderizado antes de o
  relógio andar (teto curto, registrado no DIAG) — nada de
  misturar para preto. Áudio do PVW fica com a cadeia ligada em
  volume 0 (sem mute que desliga/reabre a saída no TAKE).
- Trabalho pesado fora do fade: VU, badges de Inputs, autosave
  e leitura de hwdec pausam durante a transição; progresso/UI
  do fade só depois de desenhar o quadro.
- Fallback nunca silencioso: aviso persistente na barra de
  status com o motivo, erro GL/libmpv em
  Documentos/A_Media_Presenter/compositor.log e botão no DIAG
  p/ tentar o compositor de novo. DIAG/log mostram motor no
  TAKE, duração configurada/exibida, clique→1º quadro, tempo
  total e os intervalos dos 10 primeiros quadros.
- Caminho clássico: cortina preta com opacidade corrigida
  (estava invertida = preto/desbotamento no início) e pré-buffer
  do fader clássico sem esperar 900 ms à toa.

v3.1.0 — Presenter solo + fade sem engasgos:
- Removidos os programas embutidos Cronômetro e Download
  (páginas independentes e payloads): só o Studio Presenter.
  O cronômetro/relógio interno do studio e o download da
  playlist continuam, pois são recursos do próprio Presenter.
- PVW VIVO estilo vMix: o vídeo do Preview toca continuamente
  (mudo, em loop entre as marcas IN/OUT) em vez de ficar
  pausado no IN e acordar no TAKE — decoder quente, primeiros
  quadros sem engasgo. TAKE/CUT entram da posição atual do
  PVW, sem seek. Pausar o PVW manualmente continua valendo.
  Desliga com "pvw_vivo": false em "operador" no config.json.
- hwdec explícito nos decks do compositor e cache/demuxer mais
  leve p/ GPU integrada; diagnóstico fotografável (botão DIAG):
  motor ativo/fallback, hwdec de cada deck, render ms/frame,
  quadros apresentados/perdidos e intervalos entre quadros da
  última transição (mín/média/máx + atrasados). Cada transição
  é registrada em Documentos/A_Media_Presenter/transicoes.log.

v3.0.0 — Compositor permanente estilo vMix/OBS (render API libmpv):
- PGM e PVW renderizam via vo=libmpv + MpvRenderContext para
  texturas OpenGL dentro de um QOpenGLWidget permanente na área do
  PGM; o shader mistura os dois lados com uniform t (0=PGM,
  1=PVW). Não existe mais "modo transição": sem janela overlay,
  sem decodificação paralela e sem seek de handoff no fim — ao
  completar, os decks trocam de papel (como vMix/OBS).
- TELÃO (e telões extras) desenham a mesma textura composta, com
  contextos OpenGL compartilhados. Monitor PVW desenha a textura
  do lado PVW. Stills (imagem/PDF/slide/cronômetro) viram textura
  e misturam igual a vídeo.
- Pacing por vsync (frameSwapped + report_swap), t sempre de
  relógio/fader, BLOCK_FOR_TARGET_TIME=0, alpha LINEAR (como o
  Fade do OBS), áudio equal-power entre os decks.
- hwdec=auto-safe nos decks do compositor, com log de
  hwdec-current e do tempo de render/frame (estilo Render Time).
- Fallback total e automático: sem render API/OpenGL (ou com
  "compositor": false no config.json, --sem-compositor ou
  AMP_COMPOSITOR=0), volta ao comportamento da v2.1.0 (decks por
  wid + GpuFaderEngine). Câmera/cronômetro PIP seguem no caminho
  antigo quando o compositor não cobre o caso.

v2.1.0 — Polimento final (transição mais macia + acabamento):
- Transição: curva cúbica suave (menos "segura nas pontas" que a
  quintica em fades curtos), tick casado com a taxa da tela, overlay
  continua tocando o vídeo que entra enquanto o MPV assume (sem
  congelar no fim), saída do overlay só com o quadro confirmado
  (micro-fade só se o MPV demorar), pré-decodificação antes de
  mostrar o overlay, relógio da fonte que sai alinhado ao PGM real
  (sem pulo de movimento no início), menos trabalho por tick na GUI
  (raise/UI/áudio com throttle), fader manual com resposta imediata
  ao mouse e suavização por tempo.
- Decoder do fader: PyAV (FFmpeg) como caminho principal — seek
  preciso, pts exatos, rotação de celular tratada — com fallback
  automático para OpenCV (que também ganhou rotação explícita).
  Fotos com EXIF de orientação entram em pé no crossfade.
- Configurações do operador persistem entre aberturas (transição,
  duração do fade, Fade PPT, volumes, formato do telão, auto
  próximo/loop, FTB, fade de música) no config.json existente.
- Logo/ícone do Alan empacotados na build (janela, barra de
  tarefas e arquivo .exe).
- Log nos excepts de mídia/playlist/inputs/telão que escondiam
  falhas do operador; revisão dos fluxos principais.
- Workflow do Windows nas actions atuais (Node 24).

v2.0.0 — Fader de transição estilo vMix/OBS:
- Crossfade real PVW→PGM composto na GPU (QOpenGLWidget + shader,
  com fallback raster QPainter) para imagem/vídeo/PDF em qualquer
  combinação; DIP pelo preto no shader; CUT inalterado.
- Fader manual horizontal (T-bar) sob os monitores: arrastar mistura
  ao vivo, soltar depois da metade completa, antes volta sem cortar.
- Decodificação em threads (GUI nunca bloqueia), primeiro quadro via
  screenshot-raw do MPV (sem pulo no início) e overlay mantido até o
  MPV assumir por baixo (sem flash no fim).
- Áudio em crossfade real via deck PVW quando ele está com o alvo.
- Padrões estilo vMix: transição FADE, duração 500 ms.
- Anomalias corrigidas: force_blank inexistente, código morto de
  transição legada, chave duplicada, recuperação de transição zumbi
  vazando overlay/volume, closeEvent sem cancelar transição, cortina
  do fallback sem acompanhar a janela, imports mortos.
  (Lista completa no relatório da v2.0.0.)
- Acabamento v2.0.0: miniaturas/duração fora da thread da GUI
  (ThumbWorker com fila e cancelamento), log nos excepts críticos de
  corte/transição/áudio/carregamento, busca de ffmpeg/yt-dlp também
  na pasta do executável e no _MEIPASS (build congelada), flag
  oculta --versao.
"""

APP_VERSION = "3.2.4"

import os
import sys

# Flag oculta de versão (smoke test da build): sai antes de importar
# Qt/MPV, então funciona mesmo sem interface gráfica.
if "--versao" in sys.argv[1:] or "--version" in sys.argv[1:]:
    print(f"A Media Presenter {APP_VERSION}")
    sys.exit(0)
import ctypes
import tempfile
import time
import json
import threading
import collections
from pathlib import Path

_LOG_RL_LAST = {}
def log_rate_limited(tag, err, interval=5.0):
    """Log de falha repetida (tick/sync) sem inundar o console: 1x/intervalo por tag."""
    try:
        now = time.time()
        if now - _LOG_RL_LAST.get(tag, 0.0) >= interval:
            _LOG_RL_LAST[tag] = now
            print(f"[{tag}]", err)
    except Exception:
        pass

# OpenCV é opcional: usado apenas para crossfade visual real entre vídeos.
try:
    import numpy as np
except Exception:
    np = None
try:
    import cv2
    CV2_OK = np is not None
except Exception:
    cv2 = None
    CV2_OK = False

# PyAV (bindings do FFmpeg) é o decoder preferido do fader de transição:
# seek preciso, pts exatos e rotação de celular tratada. Sem ele, o
# fader usa o OpenCV; sem os dois, cai para o caminho antigo.
try:
    import av as _av
    PYAV_OK = True
except Exception:
    _av = None
    PYAV_OK = False

def _app_dirs_for_dll():
    """Pastas onde o app procura libmpv (script, exe, _MEIPASS, Documents)."""
    dirs = []
    try:
        if getattr(sys, "frozen", False):
            dirs.append(Path(sys.executable).resolve().parent)
            meipass = getattr(sys, "_MEIPASS", None)
            if meipass:
                dirs.append(Path(meipass))
        else:
            dirs.append(Path(__file__).resolve().parent)
    except Exception:
        pass
    try:
        dirs.append(Path(sys.executable).resolve().parent)
    except Exception:
        pass
    try:
        dirs.append(Path.cwd())
    except Exception:
        pass
    try:
        dirs.append(Path.home() / "Documents" / "A_Media_Presenter")
    except Exception:
        pass
    return dirs


def configure_mpv():
    """Localiza e prepara a DLL nativa do MPV no Windows antes de importar python-mpv.

    Aceita libmpv-2.dll/mpv-2.dll e versões 1.x. Também registra a pasta com
    os.add_dll_directory(), atualiza PATH e procura recursivamente em locais
    comuns, o que ajuda quando o pacote libmpv foi extraído em uma subpasta.
    """
    dll_names = ("libmpv-2.dll", "mpv-2.dll", "libmpv-1.dll", "mpv-1.dll")
    candidates = []

    def add_folder(folder):
        try:
            folder = Path(folder)
            if folder.is_dir():
                candidates.append(folder)
        except Exception:
            pass

    # Primeiro: pasta do .py ou do .exe.
    for d in _app_dirs_for_dll():
        add_folder(d)

    if sys.platform == "win32":
        extra = [
            Path(r"C:\Program Files\mpv"),
            Path(r"C:\Program Files (x86)\mpv"),
            Path(r"C:\mpv"),
            Path(r"C:\libmpv"),
            Path.home() / "Downloads",
            Path.home() / "Downloads" / "libmpv",
            Path.home() / "Downloads" / "mpv",
            Path.home() / "Desktop" / "libmpv",
            Path.home() / "Desktop" / "mpv",
            Path.home() / "Documents" / "libmpv",
            Path.home() / "Documents" / "mpv",
            Path.home() / "scoop" / "apps" / "mpv" / "current",
        ]
        for d in extra:
            add_folder(d)

    # PATH atual.
    for part in os.environ.get("PATH", "").split(os.pathsep):
        if part:
            add_folder(part)

    # Também verifica subpastas dos locais mais prováveis.
    # Isso cobre, por exemplo, Downloads\mpv-dev-x86_64-...\bin.
    recursive_roots = []
    for d in list(candidates):
        try:
            if d.exists() and d not in recursive_roots:
                recursive_roots.append(d)
        except Exception:
            pass
    for root in recursive_roots[:25]:
        try:
            for name in dll_names:
                direct = root / name
                if direct.is_file():
                    candidates.append(root)
                    break
            # limite de profundidade para não varrer o disco inteiro
            for f in root.rglob("*.dll"):
                try:
                    if f.name.lower() in {n.lower() for n in dll_names}:
                        candidates.append(f.parent)
                        break
                except Exception:
                    continue
        except Exception:
            pass

    seen = set()
    for folder in candidates:
        try:
            folder = Path(folder).resolve()
            key = str(folder).lower()
        except Exception:
            key = str(folder).lower()
        if key in seen:
            continue
        seen.add(key)

        for name in dll_names:
            dll = folder / name
            try:
                if not dll.is_file():
                    continue
            except Exception:
                continue

            folder_s = str(folder)

            # Windows 10/11: adiciona explicitamente a pasta ao mecanismo
            # moderno de busca de DLLs antes de importar python-mpv.
            try:
                if hasattr(os, "add_dll_directory"):
                    os.add_dll_directory(folder_s)
            except Exception as e:
                print(f"[MPV] add_dll_directory: {e}")

            # Mantém compatibilidade com ctypes/python-mpv e subprocessos.
            os.environ["PATH"] = folder_s + os.pathsep + os.environ.get("PATH", "")

            # Não bloqueia o programa se a carga antecipada falhar: o MPV pode
            # depender de DLLs auxiliares que serão resolvidas após PATH/add_dll_directory.
            if sys.platform == "win32":
                try:
                    ctypes.CDLL(str(dll))
                except Exception as e:
                    print(f"[MPV] carga antecipada de {dll.name}: {e}")

            print(f"[MPV] DLL encontrada: {dll}")
            return folder_s

    print("[MPV] Nenhuma libmpv-2.dll/mpv-2.dll/libmpv-1.dll/mpv-1.dll encontrada.")
    return None


MPV_PATH = configure_mpv()

mpv = None
MPV_OK = False
MPV_ERROR = ""
try:
    import mpv as _mpv_mod
    mpv = _mpv_mod
    MPV_OK = True
except Exception as e:
    mpv = None
    MPV_OK = False
    MPV_ERROR = f"{type(e).__name__}: {e}"
    print("[MPV] import:", MPV_ERROR)


def _mpv_help_text():
    extra = f"\n\nDetalhe: {MPV_ERROR}" if MPV_ERROR else ""
    return (
        "O MPV (vídeo) não está disponível.\n\n"
        "O programa VAI ABRIR mesmo assim (cronômetro, aviso, câmera).\n"
        "Para PVW/PGM/TELÃO de vídeo:\n\n"
        "1) python -m pip install -U python-mpv\n\n"
        "2) Coloque libmpv-2.dll na MESMA PASTA deste .py\n"
        "   (pacote DEV 64 bits: mpv-dev-x86_64-....7z)\n"
        "   https://sourceforge.net/projects/mpv-player-windows/files/libmpv/\n\n"
        "3) Copie também as outras .dll da pasta extraída."
        + extra
    )


def _mpv_base_kwargs(no_audio=False, low_latency=False):
    """Opções MPV para embed estável + baixa latência (PGM/TELÃO).

    low_latency=True no TELÃO (sem áudio): segue o PGM com menos atraso.
    Não usa gambiarra que quebre o player — só flags suportadas e seguras.
    """
    kw = {
        "keep_open": "yes",
        "idle": "yes",
        "osc": "no",
        "input_default_bindings": "no",
        "input_vo_keyboard": "no",
        "input_cursor": "no",
        "osd_level": 0,
        "hr_seek": "yes",
        "hr_seek_framedrop": "yes",
        "force_window": "no",
        "cursor_autohide": "1000",
        "vo": "gpu",
        "hwdec": "auto-safe",
        "gpu_hwdec_interop": "auto",
        # Buffer generoso no PVW/PGM (estilo OBS/vMix) — reduz hitch em arquivo grande
        "cache": "yes",
        "demuxer_max_bytes": "200M",
        "demuxer_max_back_bytes": "75M",
        "demuxer_readahead_secs": "5.0",
        "cache_secs": "15",
        "framedrop": "vo",
        "video_sync": "audio",
        "interpolation": "no",
        "tscale": "oversample",
    }
    if no_audio:
        kw["audio"] = "no"
        # espelho de vídeo: não espera relógio de áudio
        kw["video_sync"] = "desync"
        kw["untimed"] = "no"
        if low_latency:
            # TELÃO escravo LOCKED: prioridade = zero engasgo/frame-repeat na projeção.
            # Buffer generoso o bastante p/ não underrun; sync fino por rate (não por seek).
            kw["cache"] = "yes"
            kw["demuxer_readahead_secs"] = "0.80"
            kw["demuxer_max_bytes"] = "40M"
            kw["demuxer_max_back_bytes"] = "14M"
            kw["cache_secs"] = "2.0"
            kw["video_sync"] = "desync"
            kw["framedrop"] = "vo"
            kw["hr_seek"] = "yes"
            kw["hr_seek_framedrop"] = "yes"
            kw["interpolation"] = "no"
            kw["untimed"] = "no"
            kw["audio"] = "no"

    elif sys.platform == "win32":
        # shared mode: obrigatório para loopback/VU ouvir o que o MPV toca
        kw["ao"] = "wasapi"
        kw["audio_exclusive"] = "no"
        kw["audio_buffer"] = "0.08"
    if not no_audio:
        # VU real: medição contínua no pipeline de áudio
        kw["af"] = "lavfi=[astats=metadata=1:reset=1:length=0.05]"
    return kw


def create_mpv_player(wid=None, no_audio=False, extra=None, low_latency=False):
    """Cria um player MPV embutido (wid = HWND/XID como int/str)."""
    if not MPV_OK or mpv is None:
        return None
    kw = _mpv_base_kwargs(no_audio=no_audio, low_latency=low_latency)
    if extra:
        kw.update(extra)
    if wid is not None and int(wid) != 0:
        kw["wid"] = str(int(wid))
    try:
        return mpv.MPV(**kw)
    except Exception as e:
        print("[MPV] create:", e)
        if kw.get("vo") == "libmpv":
            # Compositor: sem render API não há fallback silencioso
            # (vo=gpu sem wid abriria janela própria do mpv). Quem
            # chamou decide voltar ao caminho wid.
            return None
        kw.pop("vo", None)
        kw.pop("hwdec", None)
        try:
            if wid is not None and int(wid) != 0:
                kw["wid"] = str(int(wid))
            return mpv.MPV(**kw)
        except Exception as e2:
            print("[MPV] create fallback:", e2)
            return None


def create_mpv_aux():
    """Player auxiliar (só duração / snapshot) — sem janela, sem áudio."""
    if not MPV_OK or mpv is None:
        return None
    try:
        return mpv.MPV(
            video=False,
            audio="no",
            idle="yes",
            keep_open="yes",
            osc="no",
            input_default_bindings="no",
            force_window="no",
            vo="null",
        )
    except Exception:
        try:
            return mpv.MPV(video=False, audio="no", idle="yes", keep_open="yes")
        except Exception as e:
            print("[MPV] aux:", e)
            return None

from PySide6.QtCore import QEvent, Qt, QTimer, Signal, QSize, QThread, QTime, QPoint, QUrl, QRect, QElapsedTimer, QObject
from PySide6.QtGui import (
    QFont, QFontMetrics, QKeySequence, QShortcut, QPixmap, QIcon, QImage,
    QImageReader, QGuiApplication, QPainter, QColor, QLinearGradient,
    QPalette, QBrush, QPen
)
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFrame,
    QHBoxLayout, QLabel, QListWidget, QListView, QAbstractItemView, QListWidgetItem, QMainWindow,
    QMessageBox, QPushButton, QSlider, QSpinBox, QVBoxLayout, QWidget,
    QSplitter, QSizePolicy, QMenu, QGraphicsOpacityEffect,
    QTabWidget, QLineEdit, QProgressBar, QColorDialog, QScrollArea, QTextEdit,
)
# Compositor permanente (v3.0.0): render API do libmpv + OpenGL.
# Import protegido: sem esses módulos, o programa segue no caminho
# antigo (decks por wid + GpuFaderEngine) sem quebrar nada.
try:
    from PySide6.QtOpenGLWidgets import QOpenGLWidget
    from PySide6.QtOpenGL import (
        QOpenGLShaderProgram, QOpenGLShader, QOpenGLBuffer,
        QOpenGLVertexArrayObject, QOpenGLFramebufferObject,
        QOpenGLFramebufferObjectFormat, QOpenGLTexture,
    )
    from PySide6.QtGui import QSurfaceFormat
    COMP_GL_OK = True
except Exception:
    QOpenGLWidget = None
    QOpenGLShaderProgram = None
    QOpenGLShader = None
    QOpenGLBuffer = None
    QOpenGLVertexArrayObject = None
    QOpenGLFramebufferObject = None
    QOpenGLFramebufferObjectFormat = None
    QOpenGLTexture = None
    QSurfaceFormat = None
    COMP_GL_OK = False
try:
    from PySide6.QtMultimedia import (
        QMediaPlayer, QAudioOutput, QMediaDevices, QCamera,
        QMediaCaptureSession, QCameraDevice, QAudioDevice, QVideoSink,
    )
    try:
        from PySide6.QtMultimediaWidgets import QVideoWidget
    except Exception:
        QVideoWidget = None
    QT_MM_OK = True
except Exception:
    QMediaPlayer = None
    QAudioOutput = None
    QMediaDevices = None
    QCamera = None
    QMediaCaptureSession = None
    QCameraDevice = None
    QAudioDevice = None
    QVideoWidget = None
    QT_MM_OK = False

VIDEO_EXTS = {
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".m4v",
    ".mpeg", ".mpg", ".ts", ".m2ts", ".flv", ".vob", ".ogv", ".3gp",
}
IMAGE_EXTS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".webp", ".gif", ".tif", ".tiff",
}
PDF_EXTS = {".pdf"}
SLIDE_EXTS = {".ppt", ".pptx", ".odp", ".pps", ".ppsx"}
AUDIO_EXTS = {
    ".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".wma", ".opus", ".aiff", ".aif",
}

try:
    import fitz  # PyMuPDF
    PYMUPDF_OK = True
except Exception:
    fitz = None
    PYMUPDF_OK = False


class MotorGuard:
    """Isola falhas por motor (PVW / PGM / Playlist / TELÃO / PPT).
    Um erro num setor não deve derrubar os outros.
    """
    def __init__(self, name: str):
        self.name = str(name)

    def run(self, fn, *args, default=None, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as e:
            print(f"[motor:{self.name}] {e}")
            return default

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is not None:
            print(f"[motor:{self.name}] {exc}")
            return True  # engole — não propaga
        return False


class StudioAspectMotor:
    """Fit/Stretch em PGM + TELÃO (+ PVW se houver mídia). Independente do conteúdo do PVW."""

    @staticmethod
    def mode_from_combo(studio):
        try:
            m = str(studio.aspect_combo.currentData() or "fit").lower().strip()
            if m in ("stretch", "fill", "preencher", "cover"):
                return "stretch"
            return "fit"  # fit + 16:9/4:3/1:1 → keepaspect no PGM
        except Exception:
            return "fit"

    @staticmethod
    def window_size(widget, fallback=(1920, 1080)):
        try:
            g = widget.geometry()
            w, h = int(g.width()), int(g.height())
            if w >= 16 and h >= 16:
                return w, h
        except Exception:
            pass
        return int(fallback[0]), int(fallback[1])

    @classmethod
    def apply_deck(cls, deck, mode, w=0, h=0):
        if deck is None:
            return False
        try:
            deck.set_aspect(mode, int(w or 0), int(h or 0))
            return True
        except Exception as e:
            print(f"[aspect:{getattr(deck, 'name', '?')}]", e)
            return False

    @classmethod
    def apply_all_studio(cls, studio, force_bind=False):
        """Aplica Fit/Stretch no PGM e no TELÃO sempre; PVW só se tiver mídia.

        Não depende do PVW estar carregado para o TELÃO/PGM funcionarem.
        """
        mode = cls.mode_from_combo(studio)

        # --- TELÃO (prioridade) ---
        w = h = 0
        try:
            if studio._telao_is_open():
                w, h = cls.window_size(studio.output_window)
        except Exception as e:
            log_rate_limited("StudioAspectMotor.apply_all_studio", e)
        if w < 16 or h < 16:
            try:
                idx = studio._preferred_telao_monitor_index()
                screens = QGuiApplication.screens()
                if screens and 0 <= int(idx) < len(screens):
                    g = screens[int(idx)].geometry()
                    w, h = g.width(), g.height()
            except Exception:
                w, h = 1920, 1080
        if w < 16 or h < 16:
            w, h = 1920, 1080

        try:
            studio.output.set_aspect(mode, w, h)
        except Exception as e:
            print("[aspect:output]", e)
        try:
            studio.output_window.aspect.set_still_mode(mode)
            if getattr(studio.output_window.aspect, "_mode", "") == "still":
                studio.output_window.aspect._layout_child(defer_video=False)
        except Exception as e:
            log_rate_limited("StudioAspectMotor.apply_all_studio", e)

        # --- PGM (sempre, mesmo sem PVW) ---
        try:
            pg = studio.pgm_aspect.geometry()
            studio.pgm.set_aspect(mode, max(2, pg.width()), max(2, pg.height()))
        except Exception as e:
            print("[aspect:pgm]", e)
        try:
            studio.pgm_aspect.set_still_mode(mode)
            if getattr(studio.pgm_aspect, "_mode", "") == "still":
                studio.pgm_aspect._layout_child(defer_video=False)
        except Exception as e:
            log_rate_limited("StudioAspectMotor.apply_all_studio", e)

        # --- PVW (só se houver algo carregado) ---
        try:
            if getattr(studio, "pvw_path", None) or getattr(studio, "pvw_kind", None) in ("video", "image", "pdf", "slide"):
                pv = studio.pvw_aspect.geometry()
                studio.pvw.set_aspect(mode, max(2, pv.width()), max(2, pv.height()))
                try:
                    studio.pvw_aspect.set_still_mode(mode)
                except Exception as e:
                    log_rate_limited("StudioAspectMotor.apply_all_studio", e)
        except Exception as e:
            print("[aspect:pvw]", e)

        # extras de telão
        try:
            for pack in list((getattr(studio, "_telao_extras", None) or {}).values()):
                try:
                    win, deck = pack
                    g2 = win.geometry()
                    w2, h2 = max(2, g2.width()), max(2, g2.height())
                    if deck is not None:
                        deck.set_aspect(mode, w2, h2)
                    try:
                        win.aspect.set_still_mode(mode)
                    except Exception as e:
                        log_rate_limited("StudioAspectMotor.apply_all_studio", e)
                except Exception as e:
                    log_rate_limited("StudioAspectMotor.apply_all_studio", e)
        except Exception as e:
            log_rate_limited("StudioAspectMotor.apply_all_studio", e)

        if force_bind:
            for deck in (getattr(studio, "pgm", None), getattr(studio, "output", None)):
                try:
                    if deck is not None and hasattr(deck, "_bind"):
                        deck._bind(force=False)
                except Exception as e:
                    log_rate_limited("StudioAspectMotor.apply_all_studio", e)
        return mode


class StudioTimelineMotor:
    """Biblioteca local: seek/pause/play das timelines PVW e PGM (Studio)."""

    @staticmethod
    def safe_length(deck):
        try:
            if deck is None:
                return 0
            L = int(deck.length() or 0)
            if L > 0:
                return L
            return int(getattr(deck, "_last_len_ms", 0) or 0)
        except Exception:
            return 0

    @staticmethod
    def clamp_ms(ms, leng):
        try:
            ms = int(ms)
        except Exception:
            return 0
        if leng <= 0:
            return max(0, ms)
        return max(0, min(ms, max(0, leng - 80)))

    @classmethod
    def seek_ratio(cls, deck, ratio_0_1000, mirror=None, exact=True):
        with MotorGuard(f"timeline:{getattr(deck, 'name', '?')}"):
            if deck is None:
                return False
            leng = cls.safe_length(deck)
            if leng <= 0:
                return False
            v = max(0, min(1000, int(ratio_0_1000)))
            tm = cls.clamp_ms(int(leng * v / 1000), leng)
            deck.set_time(tm, exact=exact)
            if mirror is not None:
                try:
                    mirror.set_time(tm, exact=False)
                except Exception:
                    pass
            return True
        return False






# =============================================================================
# LEGENDAS / STT — microfone → texto em tempo real → PVW / monitores
# Requer: pip install SpeechRecognition pyaudio  (Windows: pip install pipwin && pipwin install pyaudio)
# =============================================================================


# =============================================================================
# ABA LEGENDAS — offline-first (Vosk streaming) · reconstruída do zero
# pip install vosk sounddevice numpy
# Modelo PT: https://alphacephei.com/vosk/models  → vosk-model-small-pt-0.3
# Extraia em: Documents/A_Media_Presenter/vosk-models/  ou pasta do programa
# =============================================================================

STT_LANGUAGES = [
    ("Português (Brasil)", "pt-BR"),
    ("Português (Portugal)", "pt-PT"),
    ("English (US)", "en-US"),
    ("English (UK)", "en-GB"),
    ("Español", "es-ES"),
    ("Español (Latam)", "es-MX"),
    ("Français", "fr-FR"),
    ("Deutsch", "de-DE"),
    ("Italiano", "it-IT"),
    ("日本語", "ja-JP"),
    ("中文", "zh-CN"),
    ("Русский", "ru-RU"),
    ("العربية", "ar-SA"),
]


def _stt_model_search_dirs():
    dirs = []
    for p in (
        Path.cwd(),
        Path(__file__).resolve().parent if "__file__" in dir() else None,
        Path(sys.executable).resolve().parent,
        Path.home() / "Documents" / "A_Media_Presenter" / "vosk-models",
        Path.home() / "Documents" / "A_Media_Presenter",
        Path.home() / "Documents" / "vosk-models",
        Path.home() / "Downloads",
    ):
        if p is None:
            continue
        try:
            dirs.append(Path(p))
        except Exception:
            pass
    if getattr(sys, "frozen", False):
        try:
            dirs.append(Path(sys.executable).resolve().parent)
            me = getattr(sys, "_MEIPASS", None)
            if me:
                dirs.append(Path(me))
        except Exception:
            pass
    return dirs



def download_vosk_pt_model(progress_cb=None):
    """Baixa e extrai vosk-model-small-pt-0.3 em Documents/A_Media_Presenter/vosk-models."""
    import urllib.request
    import zipfile
    dest_root = Path.home() / "Documents" / "A_Media_Presenter" / "vosk-models"
    dest_root.mkdir(parents=True, exist_ok=True)
    target = dest_root / "vosk-model-small-pt-0.3"
    if target.is_dir() and ((target / "am").is_dir() or (target / "conf").is_dir()):
        return target
    url = "https://alphacephei.com/vosk/models/vosk-model-small-pt-0.3.zip"
    zip_path = dest_root / "vosk-model-small-pt-0.3.zip"
    if progress_cb:
        progress_cb("Baixando modelo PT (~40 MB)…")
    urllib.request.urlretrieve(url, str(zip_path))
    if progress_cb:
        progress_cb("Extraindo modelo…")
    with zipfile.ZipFile(str(zip_path), "r") as zf:
        zf.extractall(str(dest_root))
    try:
        zip_path.unlink()
    except Exception:
        pass
    if target.is_dir():
        return target
    # nome pode variar após extract
    found = find_vosk_model_dirs()
    return found[0] if found else None


def find_vosk_model_dirs():
    found, seen = [], set()
    for base in _stt_model_search_dirs():
        try:
            if not base.exists():
                continue
        except Exception:
            continue
        candidates = [base]
        try:
            candidates.extend([c for c in base.iterdir() if c.is_dir()])
        except Exception:
            pass
        for c in candidates:
            try:
                # pasta de modelo Vosk tem am/ ou conf/ ou final.mdl
                ok = (
                    (c / "am").is_dir()
                    or (c / "conf").is_dir()
                    or (c / "final.mdl").is_file()
                    or (c / "ivector").is_dir()
                )
                if not ok:
                    continue
                key = str(c.resolve())
                if key in seen:
                    continue
                seen.add(key)
                found.append(c)
            except Exception:
                continue
    return found


class SttWorker(QThread):
    """Streaming offline com Vosk (parciais em tempo quase real)."""
    text_ready = Signal(str)
    partial_ready = Signal(str)
    status = Signal(str)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.lang = "pt-BR"
        self._running = False
        self._device_index = None
        self._vocab = []
        self._model_path = None

    def configure(self, *, lang="pt-BR", device_index=None, vocab=None, model_path=None):
        self.lang = lang or "pt-BR"
        try:
            self._device_index = int(device_index) if device_index is not None and int(device_index) >= 0 else None
        except Exception:
            self._device_index = None
        self._vocab = [str(w).strip() for w in (vocab or []) if str(w).strip()]
        self._model_path = model_path

    def stop(self):
        self._running = False

    @staticmethod
    def list_mics():
        out = []
        try:
            import sounddevice as sd
            for i, d in enumerate(sd.query_devices()):
                if int(d.get("max_input_channels") or 0) <= 0:
                    continue
                name = str(d.get("name") or f"Mic {i}")
                out.append((i, f"{i}: {name}"))
        except Exception as e:
            print("[stt mics]", e)
        return out

    @staticmethod
    def polish(text: str) -> str:
        t0 = " ".join((text or "").split()).strip()
        if not t0:
            return t0
        if t0[0].islower():
            t0 = t0[0].upper() + t0[1:]
        if t0[-1] in ".!?…":
            return t0
        low = t0.lower().rstrip(".!?…")
        qs = ("quem ", "qual ", "quais ", "quando ", "onde ", "como ", "por que ", "porque ", "o que ", "what ", "who ", "where ", "when ", "why ", "how ")
        if any(low.startswith(q) for q in qs):
            return t0 + "?"
        if any(w in low for w in ("obrigado", "obrigada", "amém", "amen", "parabéns", "aleluia", "glória")) and len(low.split()) <= 8:
            return t0 + "!"
        if len(t0.split()) >= 3:
            return t0 + "."
        return t0

    @staticmethod
    def apply_vocab(text: str, vocab) -> str:
        if not text or not vocab:
            return text
        import re
        out = text
        for term in sorted(vocab, key=len, reverse=True):
            if len(term) < 2:
                continue
            try:
                out = re.compile(re.escape(term), re.IGNORECASE).sub(term, out)
            except Exception:
                pass
        return out

    def _final(self, txt: str):
        txt = self.polish(str(txt or "").strip())
        txt = self.apply_vocab(txt, self._vocab)
        if txt:
            self.text_ready.emit(txt)

    def run(self):
        self._running = True
        try:
            import sounddevice as sd
            import importlib
            importlib.import_module("numpy")  # sonda de dependência
        except Exception as e:
            self.failed.emit(
                "Falta sounddevice/numpy.\n\n"
                "  python -m pip install -U sounddevice numpy\n\n" + str(e)
            )
            self._running = False
            return
        try:
            import vosk
            import json
        except Exception as e:
            self.failed.emit(
                "Falta a biblioteca Vosk (offline).\n\n"
                "Use o MESMO Python do programa:\n\n"
                "  python -m pip install -U vosk sounddevice numpy\n\n"
                "Teste:  python -c \"import vosk; print(vosk.__version__)\"\n\n"
                + str(e)
            )
            self._running = False
            return

        model_path = self._model_path
        if not model_path:
            found = find_vosk_model_dirs()
            model_path = str(found[0]) if found else None
        if not model_path or not Path(model_path).is_dir():
            self.failed.emit(
                "Modelo Vosk não encontrado.\n\n"
                "1) Baixe: https://alphacephei.com/vosk/models\n"
                "   → vosk-model-small-pt-0.3.zip\n"
                "2) Extraia a pasta para:\n"
                "   Documents\\A_Media_Presenter\\vosk-models\\vosk-model-small-pt-0.3\\\n"
                "   ou na pasta do programa.\n"
                "3) Reinicie o A Media Presenter."
            )
            self._running = False
            return

        try:
            vosk.SetLogLevel(-1)
            model = vosk.Model(str(model_path))
        except Exception as e:
            self.failed.emit(f"Erro ao carregar modelo:\n{model_path}\n\n{e}")
            self._running = False
            return

        device = self._device_index
        rate = 16000
        try:
            if device is not None:
                info = sd.query_devices(device)
            else:
                info = sd.query_devices(kind="input")
            try:
                sd.check_input_settings(device=device, channels=1, dtype="int16", samplerate=16000)
                rate = 16000
            except Exception:
                rate = int(info.get("default_samplerate") or 16000)
        except Exception as e:
            self.failed.emit(f"Microfone inválido:\n{e}")
            self._running = False
            return

        rec = vosk.KaldiRecognizer(model, rate)
        try:
            rec.SetWords(True)
        except Exception:
            pass

        self.status.emit(f"Vosk · {Path(model_path).name} · {rate} Hz")
        block = 2000  # ~125 ms @ 16 kHz — baixa latência

        def callback(indata, frames, time_info, status):
            if not self._running:
                return
            try:
                data = bytes(indata)
                if rec.AcceptWaveform(data):
                    j = json.loads(rec.Result() or "{}")
                    txt = (j.get("text") or "").strip()
                    if txt:
                        self._final(txt)
                else:
                    j = json.loads(rec.PartialResult() or "{}")
                    part = (j.get("partial") or "").strip()
                    if part:
                        self.partial_ready.emit(part)
            except Exception:
                pass

        try:
            with sd.RawInputStream(
                samplerate=rate,
                blocksize=block,
                device=device,
                dtype="int16",
                channels=1,
                callback=callback,
            ):
                while self._running:
                    self.msleep(40)
            try:
                j = json.loads(rec.FinalResult() or "{}")
                txt = (j.get("text") or "").strip()
                if txt:
                    self._final(txt)
            except Exception:
                pass
        except Exception as e:
            self.failed.emit(f"Stream do microfone:\n{e}")
        self._running = False
        self.status.emit("Parado")


class CaptionCanvas(QWidget):
    """PVW/projeção: modo TV (2 linhas) ou rolagem."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self._lines = []
        self._partial = ""
        self._font_px = 52
        self._font_family = "Segoe UI"
        self._fg = QColor("#FFFFFF")
        self._bg = QColor("#000000")
        self._tv_mode = True
        self._tv_rows = 2
        self._scroll_speed = 42.0
        self._offset = 0.0
        self._last_t = time.time()
        self._box = True
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_tv_mode(self, on, rows=2):
        self._tv_mode = bool(on)
        self._tv_rows = max(1, min(4, int(rows)))
        self.update()

    def set_style(self, fg=None, bg=None, font_px=None, font_family=None, scroll_speed=None, box=None):
        if fg is not None:
            self._fg = QColor(fg) if not isinstance(fg, QColor) else fg
        if bg is not None:
            self._bg = QColor(bg) if not isinstance(bg, QColor) else bg
        if font_px is not None:
            self._font_px = max(12, min(200, int(font_px)))
        if font_family:
            self._font_family = str(font_family)
        if scroll_speed is not None:
            try:
                self._scroll_speed = max(5.0, min(200.0, float(scroll_speed)))
            except Exception:
                pass
        if box is not None:
            self._box = bool(box)
        self.update()

    def clear_lines(self):
        self._lines.clear()
        self._partial = ""
        self._offset = 0.0
        self.update()

    def push_text(self, text):
        text = (text or "").strip()
        if not text:
            return
        self._partial = ""
        self._lines.append(text)
        if len(self._lines) > 20:
            self._lines = self._lines[-20:]
        self.update()

    def replace_last(self, text):
        text = (text or "").strip()
        if not self._lines:
            if text:
                self._lines.append(text)
        else:
            if text:
                self._lines[-1] = text
            else:
                self._lines.pop()
        self.update()

    def set_partial(self, text):
        self._partial = (text or "").strip()
        self.update()

    def wheelEvent(self, event):
        d = event.angleDelta().y()
        if d > 0:
            self._font_px = min(200, self._font_px + 2)
        elif d < 0:
            self._font_px = max(12, self._font_px - 2)
        self.update()
        event.accept()

    def _tick(self):
        if self._tv_mode:
            return
        now = time.time()
        dt = max(0.0, min(0.1, now - self._last_t))
        self._last_t = now
        if self._lines:
            self._offset += self._scroll_speed * dt
            if self._offset > self.height():
                self._offset = self.height() * 0.3
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.fillRect(self.rect(), self._bg)
        font = QFont(self._font_family or "Segoe UI", max(10, int(self._font_px)))
        font.setBold(True)
        p.setFont(font)
        fm = p.fontMetrics()
        line_h = fm.height() + int(self._font_px * 0.28)
        safe = int(self.width() * 0.06)
        max_w = max(40, self.width() - 2 * safe)
        show = list(self._lines)
        if self._partial:
            show = show + [self._partial + "…"]
        if not show:
            p.setPen(QColor(120, 130, 150))
            p.setFont(QFont(self._font_family or "Segoe UI", 15))
            p.drawText(self.rect(), Qt.AlignCenter, "Legendas offline (Vosk) — fale no microfone…")
            p.end()
            return

        def wrap_lines(text):
            """Quebra a frase em quantas linhas couberem (nada é truncado)."""
            out, line = [], ""
            for w in str(text).split():
                trial = (line + " " + w).strip()
                if line and fm.horizontalAdvance(trial) > max_w:
                    out.append(line)
                    line = w
                else:
                    line = trial
            if line:
                out.append(line)
            return out or [""]

        def draw_line(text, y):
            p.setPen(QColor(0, 0, 0, 200))
            p.drawText(safe + 2, y + 2, max_w, line_h, Qt.AlignHCenter | Qt.AlignVCenter, text)
            p.setPen(self._fg)
            p.drawText(safe, y, max_w, line_h, Qt.AlignHCenter | Qt.AlignVCenter, text)

        if self._tv_mode:
            rows = []
            for r in show:
                rows.extend(wrap_lines(r))
            rows = rows[-max(1, self._tv_rows):]
            block_h = line_h * len(rows) + 16
            top = self.height() - safe - block_h
            if self._box:
                p.fillRect(0, top - 8, self.width(), block_h + 16, QColor(0, 0, 0, 170))
            y = top
            for r in rows:
                draw_line(r, y)
                y += line_h
            p.end()
            return

        y = self.height() - safe - int(self._offset % line_h)
        flat = []
        for text in show:
            flat.extend(wrap_lines(text))
        for text in reversed(flat):
            if y < -line_h:
                break
            draw_line(text, y)
            y -= line_h
        p.end()



# Canvas lógico 16:9 — DEVE existir ANTES das funções com default w=CRONO_CANVAS_W
CRONO_CANVAS_W, CRONO_CANVAS_H = 1920, 1080


class AvisoPreviewCanvas(QWidget):
    """PVW 16:9 da legenda/aviso — WYSIWYG no canvas 1920×1080, como o cronômetro."""

    def __init__(self, studio, parent=None):
        super().__init__(parent)
        self.studio = studio
        self.setMinimumHeight(160)
        self.setMinimumSize(280, 160)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setCursor(Qt.SizeAllCursor)
        self.setToolTip("Arraste para posicionar · Scroll = tamanho da fonte")
        self._drag = None
        self._frame = (0, 0, 1, 1)
        self._timer = QTimer(self)
        self._timer.setInterval(80)
        self._timer.timeout.connect(self.update)
        self._timer.start()

    def _content_frame(self):
        W, H = max(1, self.width()), max(1, self.height())
        ox, oy, dw, dh = _letterbox_rect(W, H, 16 / 9.0)
        self._frame = (ox, oy, dw, dh)
        return self._frame

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        pos = event.position() if hasattr(event, "position") else event.pos()
        fx, fy, fw, fh = self._content_frame()
        if fw < 1 or fh < 1:
            return
        st = self.studio
        nx, ny = getattr(st, "pos_aviso", (0.5, 0.42))
        self._drag = (float(pos.x()) - fx - nx * fw, float(pos.y()) - fy - ny * fh)
        event.accept()

    def mouseMoveEvent(self, event):
        if self._drag is None:
            return
        ox, oy = self._drag
        pos = event.position() if hasattr(event, "position") else event.pos()
        fx, fy, fw, fh = self._content_frame()
        if fw < 1 or fh < 1:
            return
        nx = max(0.08, min(0.92, (float(pos.x()) - fx - ox) / fw))
        ny = max(0.10, min(0.90, (float(pos.y()) - fy - oy) / fh))
        self.studio.pos_aviso = (nx, ny)
        self.update()
        for w in list(getattr(self.studio, "aviso_outputs", {}).values()):
            try:
                w.update()
            except Exception:
                pass
        event.accept()

    def mouseReleaseEvent(self, event):
        self._drag = None
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        s = self.studio
        delta = 8 if event.angleDelta().y() > 0 else -8
        try:
            v = max(24, min(900, int(getattr(s, "aviso_font", 96)) + delta))
            s.aviso_font = v
            s.spin_aviso_font.blockSignals(True)
            s.spin_aviso_font.setValue(v)
            s.spin_aviso_font.blockSignals(False)
        except Exception:
            pass
        self.update()
        event.accept()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.fillRect(self.rect(), QColor(18, 22, 28))
        W, H = max(1, self.width()), max(1, self.height())
        img = QImage(CRONO_CANVAS_W, CRONO_CANVAS_H, QImage.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(1.0)
        img.fill(QColor(0, 0, 0).rgb())
        ip = QPainter(img)
        try:
            _paint_aviso_scene_1080(self.studio, ip, CRONO_CANVAS_W, CRONO_CANVAS_H)
        finally:
            ip.end()
        ox, oy, dw, dh = _letterbox_rect(W, H, 16 / 9.0)
        p.drawImage(QRect(ox, oy, dw, dh), img)
        p.setPen(QPen(QColor(50, 80, 110), 2))
        p.setBrush(Qt.NoBrush)
        p.drawRect(ox, oy, dw, dh)
        p.setPen(QColor("#5A6570"))
        p.setFont(QFont("Segoe UI", 8, QFont.Bold))
        p.drawText(ox + 8, oy + dh - 8, "PVW 16:9  ·  o que você vê vai ao telão  ·  arraste · scroll")
        self._frame = (ox, oy, dw, dh)


def _paint_aviso_scene_1080(st, painter, w=CRONO_CANVAS_W, h=CRONO_CANVAS_H):
    """Cena lógica do aviso em 1920×1080 (sem vazar)."""
    painter.fillRect(0, 0, w, h, QColor(0, 0, 0))
    if getattr(st, "aviso_blackout", False):
        painter.setPen(QColor(140, 140, 140))
        f = QFont("Segoe UI")
        f.setBold(True)
        f.setPixelSize(64)
        painter.setFont(f)
        fm = painter.fontMetrics()
        t = "BLACKOUT"
        painter.drawText((w - fm.horizontalAdvance(t)) // 2, h // 2, t)
        return
    txt = (getattr(st, "aviso_text", "") or "").strip()
    if not txt:
        painter.setPen(QColor(90, 110, 130))
        f = QFont("Segoe UI")
        f.setPixelSize(36)
        painter.setFont(f)
        t = "PVW · Legenda / Aviso"
        fm = painter.fontMetrics()
        painter.drawText((w - fm.horizontalAdvance(t)) // 2, h // 2, t)
        return
    col = QColor(getattr(st, "aviso_color", "#FFEE88"))
    base = int(getattr(st, "aviso_font", 96) or 96)
    nx, ny = getattr(st, "pos_aviso", (0.50, 0.42))
    margin = 48
    max_w = max(80, w - 2 * margin)
    px = max(24, min(base, int(h * 0.22)))
    f = QFont("Segoe UI")
    f.setBold(True)
    f.setPixelSize(px)
    painter.setFont(f)
    fm = painter.fontMetrics()

    def _wrap(px_now):
        ff = QFont("Segoe UI")
        ff.setBold(True)
        ff.setPixelSize(px_now)
        painter.setFont(ff)
        fm2 = painter.fontMetrics()
        lines = []
        for para in txt.split("\n"):
            words = para.split(" ") if para else [""]
            cur = ""
            for word in words:
                test = (cur + " " + word).strip() if cur else word
                if fm2.horizontalAdvance(test) <= max_w:
                    cur = test
                else:
                    if cur:
                        lines.append(cur)
                    cur = word
            lines.append(cur)
        line_h = fm2.height() + max(4, px_now // 8)
        return lines, line_h, fm2

    lines, line_h, fm = _wrap(px)
    while len(lines) * line_h > h - 2 * margin and px > 24:
        px -= 4
        lines, line_h, fm = _wrap(px)
    painter.setPen(col)
    total_h = line_h * max(1, len(lines))
    cx = float(nx) * w
    cy = float(ny) * h
    y0 = int(cy - total_h / 2)
    y0 = max(margin, min(h - margin - total_h, y0))
    for i, ln in enumerate(lines):
        tw = fm.horizontalAdvance(ln)
        x = int(cx - tw / 2)
        x = max(margin, min(w - margin - tw, x))
        painter.drawText(x, y0 + i * line_h + fm.ascent(), ln)


class AvisoOutputWindow(QWidget):
    """Saída fullscreen do aviso em monitor escolhido (independente do PGM/TELÃO)."""

    def __init__(self, studio, parent=None):
        super().__init__(None)
        self.studio = studio
        self._screen_idx = 0
        self.setWindowTitle("A Media Presenter — Aviso")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setStyleSheet("background:#000;")
        self._blackout = False
        self._timer = QTimer(self)
        self._timer.setInterval(80)
        self._timer.timeout.connect(self.update)
        self._timer.start()

    def set_blackout(self, on: bool):
        self._blackout = bool(on)
        self.update()

    def _reassert_screen(self, idx: int):
        """Garante que o fullscreen ficou no monitor pedido (Windows às vezes volta ao PC)."""
        try:
            screens = QGuiApplication.screens()
            if not screens:
                return
            idx = max(0, min(int(idx), len(screens) - 1))
            geo = screens[idx].geometry()
            try:
                self.setScreen(screens[idx])
            except Exception:
                pass
            c = self.geometry().center()
            if not geo.contains(c):
                try:
                    self.showNormal()
                except Exception:
                    pass
                self.setGeometry(geo)
                self.showFullScreen()
                self.setGeometry(geo)
        except Exception as e:
            print("[aviso reassert]", e)

    def show_on_screen(self, screen_index: int, fullscreen: bool = True):
        screens = QGuiApplication.screens()
        if not screens:
            return
        idx = max(0, min(int(screen_index), len(screens) - 1))
        self._screen_idx = idx
        geo = screens[idx].geometry()
        try:
            if self.isFullScreen():
                self.showNormal()
        except Exception:
            pass
        try:
            self.hide()
        except Exception:
            pass
        try:
            self.setScreen(screens[idx])
        except Exception:
            pass
        self.setGeometry(geo)
        if fullscreen:
            self.show()
            self.setGeometry(geo)
            try:
                self.showFullScreen()
            except Exception:
                self.show()
            self.setGeometry(geo)
            QTimer.singleShot(60, lambda i=idx: self._reassert_screen(i))
            QTimer.singleShot(180, lambda i=idx: self._reassert_screen(i))
        else:
            self.show()
        self.raise_()
        # NÃO activateWindow: no Windows isso puxa a janela de volta ao monitor do moderador

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            try:
                self.studio._aviso_close_outputs()
            except Exception:
                try:
                    self.close()
                except Exception:
                    pass
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event):
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.SmoothPixmapTransform, True)
            p.fillRect(self.rect(), QColor(0, 0, 0))
            if getattr(self, "_blackout", False) or getattr(self.studio, "aviso_blackout", False):
                return
            st = self.studio
            txt = (getattr(st, "aviso_text", "") or "").strip()
            if not txt or not getattr(st, "aviso_active", False):
                return
            Ww, Hh = max(1, self.width()), max(1, self.height())
            img = QImage(CRONO_CANVAS_W, CRONO_CANVAS_H, QImage.Format_ARGB32_Premultiplied)
            img.setDevicePixelRatio(1.0)
            img.fill(QColor(0, 0, 0).rgb())
            ip = QPainter(img)
            try:
                _paint_aviso_scene_1080(st, ip, CRONO_CANVAS_W, CRONO_CANVAS_H)
            finally:
                ip.end()
            ox, oy, dw, dh = _letterbox_rect(Ww, Hh, 16 / 9.0)
            p.drawImage(QRect(ox, oy, dw, dh), img)
        except Exception as e:
            print("[AvisoOutput paint]", e)


class CaptionProjectionWindow(QWidget):
    """Fullscreen legendas no monitor escolhido (externo)."""

    def __init__(self, studio, parent=None):
        super().__init__(parent)
        self.studio = studio
        self.monitor_idx = 0
        self.setWindowTitle("A Media Presenter — Legendas")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setStyleSheet("background:#000;")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.canvas = CaptionCanvas(self)
        lay.addWidget(self.canvas)

    def move_to_monitor(self, idx):
        screens = list(QGuiApplication.screens() or [])
        if not screens:
            return
        idx = max(0, min(int(idx), len(screens) - 1))
        self.monitor_idx = idx
        screen = screens[idx]
        geo = screen.geometry()
        try:
            self.hide()
        except Exception:
            pass
        try:
            self.setScreen(screen)
        except Exception:
            pass
        try:
            wh = self.windowHandle()
            if wh is not None:
                wh.setScreen(screen)
        except Exception:
            pass
        self.setGeometry(geo)
        self.show()
        self.setGeometry(geo)
        try:
            self.showFullScreen()
        except Exception:
            self.showMaximized()

        def _lock():
            try:
                self.setGeometry(screen.geometry())
                if not self.isFullScreen():
                    self.showFullScreen()
                self.raise_()
                self.activateWindow()
            except Exception:
                pass

        QTimer.singleShot(50, _lock)
        QTimer.singleShot(200, _lock)

    def push_text(self, text):
        self.canvas.push_text(text)

    def replace_last(self, text):
        self.canvas.replace_last(text)

    def set_partial(self, text):
        self.canvas.set_partial(text)

    def set_tv_mode(self, on, rows=2):
        self.canvas.set_tv_mode(on, rows)

    def set_style(self, **kw):
        self.canvas.set_style(**kw)

    def clear_lines(self):
        self.canvas.clear_lines()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)


class RealtimeVuEngine:
    """Medição real do áudio (loopback) — paralelo ao MPV.

    ╔══════════════════════════════════════════════════════════════╗
    ║  LOCKED / ISOLADO — NÃO modificar sem pedido explícito.       ║
    ║  Não toca no MPV, PgmTelaoMotor, playlist nem layout.        ║
    ╚══════════════════════════════════════════════════════════════╝
    pip install sounddevice numpy
    """
    _LOCKED = True

    def __init__(self):
        self._ok = False
        self._stream = None
        self._level = 0.0
        self._peak = 0.0
        self._backend = "none"
        try:
            self._init_sounddevice()
        except Exception as e:
            print("[VU engine] init:", e)
            self._ok = False
            self._backend = "none"

    def _init_sounddevice(self):
        import sounddevice as sd
        import numpy as np

        self._sd = sd
        self._np = np

        def _callback(indata, frames, time_info, status):
            try:
                mono = indata
                if getattr(mono, "ndim", 1) > 1:
                    mono = mono.mean(axis=1)
                rms = float((mono ** 2).mean() ** 0.5)
                peak = float(abs(mono).max()) if getattr(mono, "size", 0) else 0.0
                # escala mais sensível para VU tipo broadcast
                target = max(rms * 3.0, peak * 1.1)
                target = max(0.0, min(1.0, target ** 0.5))
                if target > self._level:
                    self._level = self._level * 0.25 + target * 0.75
                else:
                    self._level = self._level * 0.72 + target * 0.28
                self._peak = max(self._peak * 0.90, peak)
            except Exception:
                pass

        devices = sd.query_devices()
        hostapis = sd.query_hostapis()
        wasapi_idx = None
        for i, h in enumerate(hostapis):
            if "wasapi" in str(h.get("name", "")).lower():
                wasapi_idx = i
                break

        # --- 1) WASAPI loopback no device de SAÍDA (o correto no Windows) ---
        candidates = []
        try:
            default_out = sd.default.device[1] if isinstance(sd.default.device, (list, tuple)) else sd.default.device
            if default_out is not None:
                candidates.append(int(default_out))
        except Exception:
            pass
        for i, d in enumerate(devices):
            try:
                if int(d.get("max_output_channels") or 0) <= 0:
                    continue
                if wasapi_idx is not None and d.get("hostapi") != wasapi_idx:
                    continue
                if i not in candidates:
                    candidates.append(i)
            except Exception:
                pass

        for out_dev in candidates:
            try:
                info = sd.query_devices(out_dev)
                sr = int(info.get("default_samplerate") or 48000)
                # loopback: channels = output channels do device
                ch_out = max(1, min(2, int(info.get("max_output_channels") or 2)))
                extra = None
                try:
                    extra = sd.WasapiSettings(loopback=True)
                except Exception:
                    try:
                        extra = sd.WasapiSettings(loopback=True, exclusive=False)
                    except Exception:
                        extra = None
                kwargs = dict(
                    samplerate=sr,
                    channels=ch_out,
                    dtype="float32",
                    blocksize=512,
                    callback=_callback,
                    device=out_dev,
                )
                if extra is not None:
                    kwargs["extra_settings"] = extra
                self._stream = sd.InputStream(**kwargs)
                self._stream.start()
                self._ok = True
                self._backend = f"sounddevice:wasapi_loopback#{out_dev}:{info.get('name','')}"
                print(f"[VU engine] ON ({self._backend})")
                return
            except Exception as e:
                print(f"[VU engine] loopback #{out_dev} falhou:", e)
                try:
                    if self._stream is not None:
                        self._stream.close()
                except Exception:
                    pass
                self._stream = None

        # --- 2) Stereo Mix / What U Hear / Mistura ---
        try:
            for i, d in enumerate(devices):
                name = str(d.get("name", "")).lower()
                if int(d.get("max_input_channels") or 0) <= 0:
                    continue
                if any(x in name for x in ("loopback", "stereo mix", "what u hear", "mistura", "wave out mix", "cable output")):
                    info = sd.query_devices(i)
                    sr = int(info.get("default_samplerate") or 44100)
                    ch = min(2, max(1, int(info.get("max_input_channels") or 2)))
                    self._stream = sd.InputStream(
                        samplerate=sr, channels=ch, dtype="float32",
                        blocksize=512, callback=_callback, device=i,
                    )
                    self._stream.start()
                    self._ok = True
                    self._backend = f"sounddevice:stereo_mix#{i}"
                    print(f"[VU engine] ON ({self._backend})")
                    return
        except Exception as e:
            print("[VU engine] stereo mix falhou:", e)
            try:
                if self._stream is not None:
                    self._stream.close()
            except Exception:
                pass
            self._stream = None

        # --- 3) default input (último recurso) ---
        try:
            info = sd.query_devices(kind="input")
            sr = int(info.get("default_samplerate") or 44100)
            ch = min(2, max(1, int(info.get("max_input_channels") or 2)))
            self._stream = sd.InputStream(
                samplerate=sr, channels=ch, dtype="float32",
                blocksize=512, callback=_callback,
            )
            self._stream.start()
            self._ok = True
            self._backend = "sounddevice:default_input"
            print(f"[VU engine] ON ({self._backend}) — se VU zerado, ative Stereo Mix no Windows")
            return
        except Exception as e:
            print("[VU engine] default input falhou:", e)
            self._ok = False
            self._backend = "none"
            raise

    def level(self):
        if not self._ok:
            return None
        return max(0.0, min(1.0, float(self._level)))

    def stop(self):
        try:
            if self._stream is not None:
                self._stream.stop()
                self._stream.close()
        except Exception:
            pass
        self._stream = None
        self._ok = False




_FFMPEG_CACHE = {"path": None, "searched": False}


def find_ffmpeg():
    """Localiza o ffmpeg: _MEIPASS (build congelada), pasta do exe/script,
    Documents/A_Media_Presenter, PATH e pastas comuns do Windows.
    Resultado em cache; None se não encontrar."""
    if _FFMPEG_CACHE["searched"]:
        return _FFMPEG_CACHE["path"]
    _FFMPEG_CACHE["searched"] = True
    import shutil
    names = ("ffmpeg.exe", "ffmpeg") if sys.platform == "win32" else ("ffmpeg", "ffmpeg.exe")
    folders = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        folders.append(Path(meipass))
    try:
        folders.append(Path(sys.executable).resolve().parent)
    except Exception:
        pass
    try:
        folders.append(Path(__file__).resolve().parent)
    except Exception:
        pass
    folders.append(Path.home() / "Documents" / "A_Media_Presenter")
    if sys.platform == "win32":
        folders += [
            Path.home() / "scoop" / "apps" / "ffmpeg" / "current" / "bin",
            Path(r"C:\ffmpeg\bin"),
            Path(r"C:\Program Files\ffmpeg\bin"),
        ]
    for folder in folders:
        for name in names:
            for cand in (folder / name, folder / "ffmpeg" / name):
                try:
                    if cand.is_file():
                        _FFMPEG_CACHE["path"] = str(cand)
                        return _FFMPEG_CACHE["path"]
                except Exception:
                    pass
    for name in names:
        p = shutil.which(name)
        if p:
            _FFMPEG_CACHE["path"] = p
            return p
    return None


class FileVuProbe:
    """Envelope RMS real da mídia (pré-calculado) — intensidade verdadeira do arquivo.

    ╔══════════════════════════════════════════════════════════════╗
    ║  LOCKED / ISOLADO — NÃO modificar sem pedido explícito.       ║
    ║  Thread em background; não bloqueia UI/PGM/TELÃO/sync.       ║
    ╚══════════════════════════════════════════════════════════════╝

    Ao carregar o vídeo, monta RMS por fatia de 50ms (ffmpeg/PyAV).
    No timer do VU só faz lookup por time_pos.
    """
    _LOCKED = True

    HOP = 0.05  # 50ms

    def __init__(self):
        self._cache = {}       # path -> list[float] 0..1
        self._building = set()
        self._level = 0.0
        self._ok_ffmpeg = False
        self._ok_av = False
        self._ffmpeg = None
        # localiza ffmpeg (PATH, pasta do app/exe, _MEIPASS, pastas comuns)
        self._ffmpeg = find_ffmpeg()
        self._ok_ffmpeg = bool(self._ffmpeg)
        try:
            import av
            self._av = av
            self._ok_av = True
        except Exception:
            self._av = None
            self._ok_av = False
        print(f"[VU file] ffmpeg={'OK' if self._ok_ffmpeg else 'no'} av={'OK' if self._ok_av else 'no'}")

    def request_build(self, path):
        """Agenda construção do envelope em thread (idempotente)."""
        if not path:
            return
        try:
            path = split_media_ref(str(path))[0]
        except Exception:
            path = str(path)
        if not path or path in self._cache or path in self._building:
            return
        if not (self._ok_ffmpeg or self._ok_av):
            return
        self._building.add(path)
        import threading
        def _run():
            try:
                # baixa prioridade: não compete com PGM/TELÃO/UI
                try:
                    import sys as _sys
                    if _sys.platform == "win32":
                        import ctypes
                        ctypes.windll.kernel32.SetThreadPriority(
                            ctypes.windll.kernel32.GetCurrentThread(), -1  # BELOW_NORMAL
                        )
                    else:
                        import os as _os
                        _os.nice(5)
                except Exception:
                    pass
                self._build(path)
            except Exception as e:
                print("[VU file] thread:", e)
                self._building.discard(path)
        threading.Thread(target=_run, daemon=True).start()

    def _build(self, path):
        try:
            env = None
            if self._ok_ffmpeg:
                env = self._build_ffmpeg(path)
            if env is None and self._ok_av:
                env = self._build_av(path)
            if env is not None and len(env) > 0:
                self._cache[path] = env
                print(f"[VU file] envelope OK ({len(env)} slices)")
            else:
                # pode já ter slices parciais publicados
                partial = self._cache.get(path)
                if partial:
                    print(f"[VU file] envelope parcial ({len(partial)} slices)")
                else:
                    print(f"[VU file] envelope FALHOU {path}")
        except Exception as e:
            print(f"[VU file] build erro: {e}")
        finally:
            self._building.discard(path)

    def _build_ffmpeg(self, path):
        """Lê PCM f32le mono 8kHz e calcula RMS a cada HOP.
        Sem janela de console no Windows; libera slices progressivamente.
        """
        import subprocess, struct, math, sys
        if not self._ffmpeg:
            return None
        cmd = [
            self._ffmpeg, "-v", "error", "-nostdin",
            "-i", path,
            "-vn", "-sn", "-dn",
            "-ac", "1", "-ar", "8000", "-f", "f32le",
            "pipe:1",
        ]
        popen_kwargs = dict(
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            bufsize=256 * 1024,
        )
        # Windows: evita o flash da janela preta do console
        if sys.platform == "win32":
            cf = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            popen_kwargs["creationflags"] = cf
            try:
                si = subprocess.STARTUPINFO()
                si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                si.wShowWindow = 0  # SW_HIDE
                popen_kwargs["startupinfo"] = si
            except Exception:
                pass
        try:
            proc = subprocess.Popen(cmd, **popen_kwargs)
        except Exception as e:
            print("[VU file] ffmpeg popen:", e)
            return None
        hop_samples = max(1, int(8000 * self.HOP))
        chunk_bytes = hop_samples * 4  # float32
        env = []
        buf = b""
        last_publish = 0
        try:
            while True:
                data = proc.stdout.read(65536)
                if not data:
                    break
                buf += data
                while len(buf) >= chunk_bytes:
                    piece = buf[:chunk_bytes]
                    buf = buf[chunk_bytes:]
                    n = hop_samples
                    s = 0.0
                    for i in range(n):
                        v = struct.unpack_from("<f", piece, i * 4)[0]
                        s += v * v
                    rms = math.sqrt(s / n) if n else 0.0
                    level = max(0.0, min(1.0, (rms * 3.2) ** 0.55))
                    env.append(level)
                # publica progresso a cada ~0.5s de áudio (10 slices) para o VU já modular
                if len(env) - last_publish >= 10:
                    self._cache[path] = list(env)
                    last_publish = len(env)
            try:
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        except Exception as e:
            print("[VU file] ffmpeg read:", e)
            try:
                proc.kill()
            except Exception:
                pass
            if env:
                self._cache[path] = list(env)
                return env
            return None
        if env:
            self._cache[path] = list(env)
        return env if env else None

    def _build_av(self, path):
        try:
            import numpy as np
        except Exception:
            np = None
        try:
            container = self._av.open(path)
        except Exception as e:
            print("[VU file] av open:", e)
            return None
        stream = None
        for s in container.streams:
            if s.type == "audio":
                stream = s
                break
        if stream is None:
            container.close()
            return None
        hop = self.HOP
        # acumula samples float em janelas de hop segundos
        env = []
        cur = []
        cur_dur = 0.0
        try:
            for frame in container.decode(stream):
                try:
                    sr = int(frame.sample_rate or stream.rate or 48000)
                    arr = frame.to_ndarray()
                    if arr is None:
                        continue
                    if np is not None:
                        f = arr.astype("float32")
                        if arr.dtype == np.int16:
                            f = f / 32768.0
                        elif arr.dtype == np.int32:
                            f = f / 2147483648.0
                        elif arr.dtype == np.uint8:
                            f = (f - 128.0) / 128.0
                        if f.ndim > 1:
                            f = f.mean(axis=0) if f.shape[0] < f.shape[-1] else f.mean(axis=-1)
                        samples = f.reshape(-1)
                        cur.append(samples)
                        cur_dur += samples.size / float(sr)
                    else:
                        continue
                    while cur_dur >= hop - 1e-6:
                        # concatena e corta uma janela
                        import numpy as _np
                        all_s = _np.concatenate(cur) if len(cur) > 1 else cur[0]
                        need = int(hop * sr)
                        if need < 1:
                            need = 1
                        if all_s.size < need:
                            break
                        win = all_s[:need]
                        rest = all_s[need:]
                        rms = float(_np.sqrt(_np.mean(win * win)))
                        level = max(0.0, min(1.0, (rms * 3.2) ** 0.55))
                        env.append(level)
                        if rest.size:
                            cur = [rest]
                            cur_dur = rest.size / float(sr)
                        else:
                            cur = []
                            cur_dur = 0.0
                except Exception:
                    continue
        except Exception as e:
            print("[VU file] av decode:", e)
        try:
            container.close()
        except Exception:
            pass
        return env if env else None

    def level_at(self, path, time_sec):
        if not path:
            return None
        try:
            path = split_media_ref(str(path))[0]
        except Exception:
            path = str(path)
        env = self._cache.get(path)
        if env is None:
            self.request_build(path)
            return None
        try:
            t = max(0.0, float(time_sec or 0.0))
        except Exception:
            t = 0.0
        idx = int(t / self.HOP)
        if idx < 0:
            idx = 0
        if idx >= len(env):
            idx = len(env) - 1
        if idx < 0:
            return 0.0
        target = float(env[idx])
        # ballistics leves
        if target > self._level:
            self._level = self._level * 0.25 + target * 0.75
        else:
            self._level = self._level * 0.70 + target * 0.30
        return float(self._level)

    def close(self):
        self._cache.clear()
        self._building.clear()


class PgmTelaoMotor:
    """BLINDADO / ISOLADO — sync PGM ↔ TELÃO + timeline pair.

    ╔══════════════════════════════════════════════════════════════╗
    ║  LOCKED DEFINITIVO — NÃO MODIFICAR / NÃO REUTILIZAR /        ║
    ║  NÃO CHAMAR set_time no TELÃO fora de:                       ║
    ║    push_video | transport | seek_pair | _align_output_to_pgm ║
    ║  Também isolado: _tick_pgm_telao_sync, clock_sync,           ║
    ║  kwargs low_latency do TELÃO em _mpv_base_kwargs.            ║
    ║  VU, playlist, thumbs, FileVuProbe, UI = FORA.               ║
    ║  Qualquer feature nova NÃO mexe neste motor.                 ║
    ╚══════════════════════════════════════════════════════════════╝

    Política de apresentação (TELÃO):
      • Buffer estável → zero underrun/engasgo
      • Sync por rate (histerese) → zero frame-repeat
      • Seek só em emergência (≥450 ms, cooldown 3 s) ou hard na entrada
      • Timeline: arraste=PGM; release=seek_pair (time real do PGM)

    PGM = mestre (áudio + relógio). TELÃO = escravo (sem áudio).
    """
    _LOCKED = True  # sentinela de isolamento — NÃO remover

    @staticmethod
    def same_file(a, b):
        try:
            if not a or not b:
                return False
            return split_media_ref(str(a))[0] == split_media_ref(str(b))[0]
        except Exception:
            return False

    @classmethod
    def seek_pair(cls, studio, t_ms, resume=None):
        """Posiciona PGM + TELÃO no mesmo tempo real (todos os codecs).

        1) PGM seek exact em t_ms
        2) Lê time_pos real do PGM (após keyframe snap)
        3) TELÃO vai para esse tempo (1 seek)
        4) resume: True=play par | False=pause par | None=não mexe

        Sem multi-seek / sem hard-align em cascata = sem flash.
        """
        with MotorGuard("pgm-telao:seek_pair"):
            try:
                t_ms = max(0, int(t_ms))
            except Exception:
                t_ms = 0
            pgm = getattr(studio, "pgm", None)
            out = getattr(studio, "output", None)
            if pgm is None:
                return False
            studio._pgm_telao_pushing = True
            studio._seeking_pgm = True
            try:
                pgm.set_time(t_ms, exact=True)
            except Exception as e:
                log_rate_limited("PgmTelaoMotor.seek_pair", e)

            def _finish():
                try:
                    # tempo REAL reportado pelo demuxer do PGM (VFR/GOP longos)
                    try:
                        actual = max(0, int(pgm.time() or t_ms))
                    except Exception:
                        actual = t_ms
                    try:
                        if (
                            out is not None
                            and studio._telao_is_open()
                            and cls.same_file(
                                getattr(pgm, "media_path", None),
                                getattr(out, "media_path", None),
                            )
                        ):
                            out.set_time(actual, exact=False)
                    except Exception as e:
                        log_rate_limited("PgmTelaoMotor.seek_pair", e)
                    if resume is True:
                        try:
                            cls.transport(studio, "play")
                        except Exception as e:
                            log_rate_limited("PgmTelaoMotor.seek_pair", e)
                    elif resume is False:
                        try:
                            cls.transport(studio, "pause")
                        except Exception as e:
                            log_rate_limited("PgmTelaoMotor.seek_pair", e)
                finally:
                    try:
                        studio._pgm_telao_pushing = False
                    except Exception as e:
                        log_rate_limited("PgmTelaoMotor.seek_pair", e)
                    try:
                        studio._seeking_pgm = False
                    except Exception as e:
                        log_rate_limited("PgmTelaoMotor.seek_pair", e)
                    # janela curta: só rate, sem rajada de seeks
                    studio._sync_after_user_seek_until = time.time() + 2.0
                    studio._last_telao_seek_ts = time.time()

            # 50ms: deixa o demuxer do PGM assentar o seek exact
            QTimer.singleShot(50, _finish)
            return True

    @classmethod
    def push_video(cls, studio, path, t0_ms=None):
        """BLINDADO — PGM→TELÃO com o mínimo de piscada (1 load / 1 play)."""
        with MotorGuard("pgm-telao:push"):
            if not studio._telao_is_open():
                return False
            out, pgm = studio.output, studio.pgm
            rate = float(getattr(studio, "current_rate", 1.0) or 1.0)
            if t0_ms is None:
                try:
                    t0_ms = max(0, int(pgm.time() or 0))
                except Exception:
                    t0_ms = 0
            try:
                was_playing = bool(pgm.is_playing())
            except Exception:
                was_playing = False

            studio._pgm_telao_pushing = True
            same = cls.same_file(getattr(out, "media_path", None), path)

            if same:
                try:
                    out.set_rate(rate)
                except Exception as e:
                    log_rate_limited("PgmTelaoMotor.push_video", e)
                try:
                    ot = max(0, int(out.time() or 0))
                except Exception:
                    ot = -99999
                # 1 soft seek no máximo — evita 2ª piscada
                if abs(ot - int(t0_ms or 0)) > 180:
                    try:
                        out.set_time(int(t0_ms or 0), exact=False)
                    except Exception as e:
                        log_rate_limited("PgmTelaoMotor.push_video", e)
                if was_playing:
                    try:
                        if not out.is_playing():
                            out.play()
                    except Exception as e:
                        log_rate_limited("PgmTelaoMotor.push_video", e)
                else:
                    try:
                        out.pause()
                    except Exception as e:
                        log_rate_limited("PgmTelaoMotor.push_video", e)
                try:
                    studio.output_state.setText("TELÃO: ONLINE")
                except Exception as e:
                    log_rate_limited("PgmTelaoMotor.push_video", e)
                studio._start_pgm_telao_clock_sync()
                QTimer.singleShot(80, lambda: setattr(studio, "_pgm_telao_pushing", False))
                return True

            # Arquivo novo: 1 load no tempo certo — sem seek extra (evita 2 piscadas)
            try:
                if getattr(studio.output_window.aspect, "_mode", "") != "video":
                    studio.output_window.aspect.show_video()
            except Exception as e:
                log_rate_limited("PgmTelaoMotor.push_video", e)
            ok = out.load(path, autoplay=bool(was_playing), start_ms=int(t0_ms or 0))
            if not ok:
                studio._pgm_telao_pushing = False
                return False
            try:
                out.set_rate(rate)
            except Exception as e:
                log_rate_limited("PgmTelaoMotor.push_video", e)
            if not was_playing:
                try:
                    out.pause()
                except Exception as e:
                    log_rate_limited("PgmTelaoMotor.push_video", e)
            try:
                studio.output_state.setText("TELÃO: ONLINE")
            except Exception as e:
                log_rate_limited("PgmTelaoMotor.push_video", e)
            studio._start_pgm_telao_clock_sync()

            def _settle():
                try:
                    out.set_rate(float(rate))
                except Exception as e:
                    log_rate_limited("PgmTelaoMotor.push_video", e)
                # não faz hard-seek aqui: load já posicionou (2ª piscada)
                if was_playing:
                    try:
                        if not out.is_playing():
                            out.play()
                    except Exception as e:
                        log_rate_limited("PgmTelaoMotor.push_video", e)
                studio._pgm_telao_pushing = False

            QTimer.singleShot(90, _settle)
            try:
                studio._mirror_pgm_to_all_telao_extras(path)
            except Exception as e:
                log_rate_limited("PgmTelaoMotor.push_video", e)
            return True
        return False


    @classmethod
    def transport(cls, studio, action):
        """play|pause no par PGM+TELÃO (lockstep simples)."""
        with MotorGuard(f"pgm-telao:{action}"):
            pgm, out = studio.pgm, studio.output
            try:
                open_t = bool(studio._telao_is_open())
            except Exception:
                open_t = False
            if action == "play":
                try:
                    pgm.play()
                except Exception as e:
                    log_rate_limited("PgmTelaoMotor.transport", e)
                if open_t:
                    try:
                        out.set_rate(float(getattr(studio, "current_rate", 1.0) or 1.0))
                    except Exception as e:
                        log_rate_limited("PgmTelaoMotor.transport", e)
                    try:
                        pt = int(pgm.time() or 0)
                        ot = int(out.time() or 0)
                        if abs(pt - ot) > 180:
                            out.set_time(pt, exact=False)
                    except Exception as e:
                        log_rate_limited("PgmTelaoMotor.transport", e)
                    try:
                        out.play()
                    except Exception as e:
                        log_rate_limited("PgmTelaoMotor.transport", e)
            elif action == "pause":
                try:
                    pgm.pause()
                except Exception as e:
                    log_rate_limited("PgmTelaoMotor.transport", e)
                if open_t:
                    try:
                        out.pause()
                    except Exception as e:
                        log_rate_limited("PgmTelaoMotor.transport", e)
            return True
        return False


class InputTileWidget(QFrame):
    """Box de Input com formato individual: Source / Widescreen / Normal / Anamorphic.

    Só grava o aspect no slot do InputsMotor. Não mexe em PGM/TELÃO/sync/PFL
    até o usuário enviar o Input ao PVW/PGM.
    """

    ASPECT_BTNS = (
        ("SRC", "source", "Source — proporção original do arquivo"),
        ("WS", "widescreen", "Widescreen — forçar 16:9"),
        ("4:3", "normal", "Normal — forçar 4:3"),
    )

    def __init__(self, studio, num, path, name, kind, aspect="source", parent=None):
        super().__init__(parent)
        self.studio = studio
        self.num = int(num)
        self.path = str(path or "")
        self.kind = str(kind or "")
        self._aspect = str(aspect or "source")
        self.setObjectName("inputTile")
        self.setFixedSize(140, 156)
        self.setStyleSheet(
            "QFrame#inputTile {"
            "  background:#121820; border:1px solid #3A4A5C; border-radius:4px;"
            "}"
            "QFrame#inputTile:hover { border-color:#5A9BE0; background:#151C28; }"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.setSpacing(2)

        self.thumb = QLabel()
        self.thumb.setFixedSize(128, 72)
        self.thumb.setAlignment(Qt.AlignCenter)
        self.thumb.setStyleSheet("background:#0A0E14; border-radius:4px; color:#6A7A8A; font-size:10px;")
        self.thumb.setText({"video": "🎬", "image": "🖼", "pdf": "📄", "slide": "📑"}.get(self.kind, "•"))
        lay.addWidget(self.thumb, 0, Qt.AlignHCenter)

        short = name if len(name) <= 15 else (name[:13] + "..")
        self.lbl = QLabel("Input %d\n%s" % (self.num, short))
        self.lbl.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.lbl.setStyleSheet("color:#E8EEF6; font-size:10px; font-weight:700; background:transparent; border:none;")
        self.lbl.setFixedHeight(28)
        lay.addWidget(self.lbl)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(2)
        self._btns = {}
        for lab, mode, tip in self.ASPECT_BTNS:
            b = QPushButton(lab)
            b.setFixedSize(32, 20)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(tip)
            b.setProperty("aspect_mode", mode)
            b.clicked.connect(lambda _=False, m=mode: self._on_aspect(m))
            row.addWidget(b)
            self._btns[mode] = b
        lay.addLayout(row)
        self._refresh_btn_styles()

    def set_thumb(self, pix):
        try:
            if pix is None or pix.isNull():
                return
            scaled = pix.scaled(128, 72, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            if scaled.width() > 128 or scaled.height() > 72:
                x = max(0, (scaled.width() - 128) // 2)
                y = max(0, (scaled.height() - 72) // 2)
                scaled = scaled.copy(x, y, 128, 72)
            self.thumb.setPixmap(scaled)
            self.thumb.setText("")
        except Exception:
            pass

    def set_aspect(self, mode):
        self._aspect = str(mode or "source")
        self._refresh_btn_styles()

    def _refresh_btn_styles(self):
        for mode, b in self._btns.items():
            if mode == self._aspect:
                b.setStyleSheet(
                    "QPushButton{background:#2A6A3A;color:#E8FFE8;border:1px solid #4ADA7A;"
                    "border-radius:3px;font-size:9px;font-weight:800;padding:0;}"
                )
            else:
                b.setStyleSheet(
                    "QPushButton{background:#1A2430;color:#A0B0C0;border:1px solid #3A4A5C;"
                    "border-radius:3px;font-size:9px;font-weight:700;padding:0;}"
                    "QPushButton:hover{border-color:#5A9BE0;color:#FFF;}"
                )

    def _on_aspect(self, mode):
        mode = str(mode or "source")
        self._aspect = mode
        self._refresh_btn_styles()
        try:
            st = self.studio
            if st is None:
                return
            motor = st._inputs_ensure_motor()
            motor.set_aspect_mode(self.num, mode)
            try:
                st._set_media_format(self.path, mode)
            except Exception as e:
                print("[InputTileWidget._on_aspect]", e)
            try:
                st.inputs_status.setText("Input %d · formato %s" % (self.num, mode))
            except Exception as e:
                print("[InputTileWidget._on_aspect]", e)
            # se a mídia já está no PVW/PGM, reaplica só nela
            try:
                path = self.path
                if path and path == getattr(st, "pvw_path", None):
                    st._inputs_schedule_format("pvw", mode)
                if path and path == getattr(st, "pgm_path", None):
                    st._inputs_schedule_format("pgm", mode)
                    if st._telao_is_open():
                        st._inputs_schedule_format("output", mode)
            except Exception as e:
                print("[InputTileWidget._on_aspect]", e)
            try:
                st._inputs_sync_aspect_combo_from_selection(self.num)
            except Exception as e:
                print("[InputTileWidget._on_aspect]", e)
        except Exception as e:
            print("[input tile aspect]", e)

    def mousePressEvent(self, event):
        self._press_pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        self._did_drag = False
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        try:
            if not (event.buttons() & Qt.LeftButton):
                super().mouseMoveEvent(event)
                return
            if getattr(self, "_did_drag", False):
                return
            pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
            start = getattr(self, "_press_pos", pos)
            if (pos - start).manhattanLength() < 10:
                super().mouseMoveEvent(event)
                return
            if not self.path or not os.path.isfile(self.path):
                super().mouseMoveEvent(event)
                return
            self._did_drag = True
            from PySide6.QtCore import QMimeData, QUrl
            from PySide6.QtGui import QDrag
            drag = QDrag(self)
            md = QMimeData()
            # um único formato principal (evita triplicar no drop)
            md.setData("application/x-amp-input-path", self.path.encode("utf-8"))
            md.setUrls([QUrl.fromLocalFile(self.path)])
            drag.setMimeData(md)
            drag.exec(Qt.CopyAction)
            return
        except Exception as e:
            print("[input drag]", e)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        try:
            if event.button() == Qt.LeftButton and not getattr(self, "_did_drag", False):
                if self.studio is not None:
                    self.studio._inputs_ensure_motor().to_pvw(self.num, arm=False)
        except Exception as e:
            print("[input tile click]", e)
        self._did_drag = False
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        try:
            if self.studio is not None:
                self.studio._inputs_ensure_motor().to_pvw(self.num, arm=True)
        except Exception:
            pass
        super().mouseDoubleClickEvent(event)



class PlaylistTileWidget(QFrame):
    """Linha da playlist com formato individual SRC / WS / 4:3 / ANA.

    Cada item (incluindo cada página de PDF/PPT via path#n) tem formato próprio.
    Isolado: não mexe em PgmTelaoMotor, PFL nem aspect global.
    """

    ASPECT_BTNS = (
        ("SRC", "source", "Source — proporção original"),
        ("WS", "widescreen", "Widescreen 16:9"),
        ("4:3", "normal", "Normal 4:3"),
    )

    def __init__(self, studio, path, kind, label, aspect="source", parent=None):
        super().__init__(parent)
        self.studio = studio
        self.path = str(path or "")
        self.kind = str(kind or "")
        self._aspect = str(aspect or "source")
        self.setObjectName("playlistTile")
        self.setMinimumHeight(52)
        self.setStyleSheet("QFrame#playlistTile{background:transparent;border:none;}")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(2, 2, 4, 2)
        lay.setSpacing(4)
        self.thumb = QLabel()
        self.thumb.setFixedSize(64, 36)
        self.thumb.setAlignment(Qt.AlignCenter)
        self.thumb.setStyleSheet(
            "background:#0A0E14;border:1px solid #2A3848;border-radius:3px;"
            "color:#6A7A8A;font-size:11px;"
        )
        self.thumb.setText({"video": "🎬", "image": "🖼", "pdf": "📄", "slide": "📑"}.get(self.kind, "•"))
        lay.addWidget(self.thumb)
        self.lbl = QLabel(label or "")
        self.lbl.setStyleSheet(
            "color:#E8EEF6;font-size:11px;font-weight:600;background:transparent;border:none;"
        )
        self.lbl.setWordWrap(True)
        self.lbl.setMinimumWidth(80)
        lay.addWidget(self.lbl, 1)
        self._btns = {}
        for lab, mode, tip in self.ASPECT_BTNS:
            b = QPushButton(lab)
            b.setFixedSize(30, 22)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, m=mode: self._on_aspect(m))
            lay.addWidget(b)
            self._btns[mode] = b
        self._refresh_btn_styles()

    def set_thumb(self, pix):
        try:
            if pix is None or pix.isNull():
                return
            scaled = pix.scaled(64, 36, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            if scaled.width() > 64 or scaled.height() > 36:
                x = max(0, (scaled.width() - 64) // 2)
                y = max(0, (scaled.height() - 36) // 2)
                scaled = scaled.copy(x, y, 64, 36)
            self.thumb.setPixmap(scaled)
            self.thumb.setText("")
        except Exception:
            pass

    def set_aspect(self, mode):
        self._aspect = str(mode or "source")
        self._refresh_btn_styles()

    def _refresh_btn_styles(self):
        for mode, b in self._btns.items():
            if mode == self._aspect:
                b.setStyleSheet(
                    "QPushButton{background:#2A6A3A;color:#E8FFE8;border:1px solid #4ADA7A;"
                    "border-radius:3px;font-size:9px;font-weight:800;padding:0;}"
                )
            else:
                b.setStyleSheet(
                    "QPushButton{background:#1A2430;color:#A0B0C0;border:1px solid #3A4A5C;"
                    "border-radius:3px;font-size:9px;font-weight:700;padding:0;}"
                    "QPushButton:hover{border-color:#5A9BE0;color:#FFF;}"
                )

    def _on_aspect(self, mode):
        mode = str(mode or "source")
        self._aspect = mode
        self._refresh_btn_styles()
        try:
            st = self.studio
            if st is None:
                return
            st._set_media_format(self.path, mode)
            try:
                if self.path == getattr(st, "pvw_path", None):
                    st._inputs_schedule_format("pvw", mode)
                if self.path == getattr(st, "pgm_path", None):
                    st._inputs_schedule_format("pgm", mode)
                    if st._telao_is_open():
                        st._inputs_schedule_format("output", mode)
            except Exception as e:
                print("[PlaylistTileWidget._on_aspect]", e)
        except Exception as e:
            print("[playlist tile aspect]", e)


class InputsMotor:
    """Motor exclusivo da aba Inputs (estilo vMix).

    Independente do motor da Playlist/Studio/PPT.
    Cada input é um slot com path + estado (idle/ready/armed).
    Conversa com a apresentação só via callbacks:
      on_to_pvw(path), on_to_pgm(path)  — fornecidos pelo StudioWindow.
    Não reutiliza StudioTimelineMotor nem a playlist.
    """

    def __init__(self):
        self.slots = []  # [{num, path, name, kind, armed, ready}]
        self._on_pvw = None
        self._on_pgm = None
        self._on_changed = None

    def bind(self, on_pvw=None, on_pgm=None, on_changed=None):
        self._on_pvw = on_pvw
        self._on_pgm = on_pgm
        self._on_changed = on_changed

    def count(self):
        return len(self.slots)

    def get(self, num):
        """num 1-based."""
        try:
            n = int(num)
            if 1 <= n <= len(self.slots):
                return self.slots[n - 1]
        except Exception:
            pass
        return None

    def path_of(self, num):
        s = self.get(num)
        return s.get("path") if s else None

    def aspect_of(self, num):
        s = self.get(num)
        if not s:
            return "source"
        return str(s.get("aspect") or "source")

    def set_aspect_mode(self, num, mode):
        """Formato da mídia no slot (pré-escolha antes de PVW/PGM)."""
        s = self.get(num)
        if not s:
            return False
        m = str(mode or "source").lower().strip()
        if m in ("original", "nativo", "src"):
            m = "source"
        if m in ("preencher", "fill", "cover"):
            m = "stretch"
        if m not in ("source", "fit", "stretch", "widescreen", "normal", "anamorphic"):
            m = "source"
        s["aspect"] = m
        return True

    def clear_armed(self):
        for s in self.slots:
            s["armed"] = False

    def add_paths(self, paths):
        """Adiciona arquivos com validação robusta. Retorna qtd adicionada."""
        added = 0
        existing = set()
        for s in self.slots:
            try:
                existing.add(os.path.normcase(os.path.abspath(s.get("path") or "")))
            except Exception:
                existing.add(str(s.get("path") or ""))
        for path in paths or []:
            try:
                path = os.path.abspath(str(path or "").strip())
            except Exception:
                path = str(path or "").strip()
            if not path:
                continue
            key = os.path.normcase(path)
            if key in existing:
                continue
            if not os.path.isfile(path):
                print(f"[InputsMotor] não é arquivo: {path}")
                continue
            try:
                if os.path.getsize(path) <= 0:
                    print(f"[InputsMotor] arquivo vazio: {path}")
                    continue
            except Exception as e:
                print(f"[InputsMotor] size fail: {path} {e}")
                continue
            try:
                kind = media_kind(path)
            except Exception:
                kind = "video" if Path(path).suffix.lower() in (
                    ".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".mpg", ".mpeg", ".wmv", ".flv"
                ) else "image"
            name = Path(path).name
            # Aba Inputs: somente vídeo e foto
            if kind not in ("video", "image"):
                print(f"[InputsMotor] Inputs só vídeo/foto (ignorado {kind}): {path}")
                continue
            self.slots.append({
                "num": 0,
                "path": path,
                "name": name,
                "kind": kind or "video",
                "aspect": "source",
                "armed": False,
                "ready": True,
            })
            existing.add(key)
            added += 1
        self._renumber()
        self._emit_changed()
        return added

    def remove_num(self, num):
        s = self.get(num)
        if not s:
            return False
        try:
            self.slots = [x for x in self.slots if x is not s]
            self._renumber()
            self._emit_changed()
            return True
        except Exception:
            return False

    def remove_path(self, path):
        path = str(path or "")
        before = len(self.slots)
        self.slots = [x for x in self.slots if x.get("path") != path]
        if len(self.slots) != before:
            self._renumber()
            self._emit_changed()
            return True
        return False

    def _renumber(self):
        for i, s in enumerate(self.slots):
            s["num"] = i + 1

    def _emit_changed(self):
        if callable(self._on_changed):
            try:
                self._on_changed()
            except Exception as e:
                print("[InputsMotor changed]", e)

    def reorder_by_paths(self, paths):
        """Reordena slots pela sequência de paths (drag-and-drop na grade)."""
        path_list = [str(x) for x in (paths or []) if x]
        by = {s.get("path"): s for s in self.slots}
        new_slots = []
        seen = set()
        for path in path_list:
            s = by.get(path)
            if s is not None and path not in seen:
                new_slots.append(s)
                seen.add(path)
        for s in self.slots:
            if s.get("path") not in seen:
                new_slots.append(s)
        self.slots = new_slots
        self._renumber()
        return True

    def to_pvw(self, num, arm=False):
        s = self.get(num)
        if not s:
            return False
        path = s.get("path")
        if not path or not os.path.isfile(path):
            s["ready"] = False
            return False
        self.clear_armed()
        if arm:
            s["armed"] = True
        if callable(self._on_pvw):
            try:
                self._on_pvw(path, arm=bool(arm), num=s["num"])
                return True
            except Exception as e:
                print("[InputsMotor to_pvw]", e)
                return False
        return False

    def to_pgm(self, num):
        s = self.get(num)
        if not s:
            return False
        path = s.get("path")
        if not path or not os.path.isfile(path):
            return False
        self.clear_armed()
        if callable(self._on_pgm):
            try:
                self._on_pgm(path, num=s["num"])
                return True
            except Exception as e:
                print("[InputsMotor to_pgm]", e)
                return False
        return False



def media_kind(path):
    s = str(path)
    if s.startswith("cam://"):
        return "camera"
    if s.startswith("crono://pip"):
        return "crono_pip"
    if s.startswith("crono://"):
        return "crono"
    # path pode ser "arquivo.pdf#3" (página 3); '#' em nome comum
    # ("culto #1.mp4") NÃO é página.
    base, _pg = split_media_ref(s)
    ext = Path(base).suffix.lower()
    if ext in VIDEO_EXTS:
        return "video"
    if ext in IMAGE_EXTS:
        return "image"
    if ext in PDF_EXTS:
        return "pdf"
    if ext in SLIDE_EXTS:
        return "slide"
    return "unknown"


def split_media_ref(ref):
    """Retorna (caminho_arquivo, pagina_0based ou None).

    Só trata "#n" como página quando n é número e a base é PDF/slide;
    assim "culto #1.mp4" continua sendo um vídeo comum.
    """
    s = str(ref)
    if "#" in s:
        base, pg = s.rsplit("#", 1)
        if pg.isdigit() and Path(base).suffix.lower() in (PDF_EXTS | SLIDE_EXTS):
            return base, max(0, int(pg))
    return s, None


def render_pdf_image(path, page_index=0, max_w=1920):
    """Renderiza página de PDF em QImage (seguro fora da thread da GUI).
    Requer pymupdf. QImage vazia em caso de falha."""
    if not PYMUPDF_OK:
        return QImage()
    doc = None
    try:
        doc = fitz.open(path)
        if page_index < 0 or page_index >= doc.page_count:
            return QImage()
        page = doc.load_page(page_index)
        rect = page.rect
        scale = min(2.0, max_w / max(1.0, float(rect.width)))
        mat = fitz.Matrix(scale, scale)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        fmt = QImage.Format_RGB888
        return QImage(pix.samples, pix.width, pix.height, pix.stride, fmt).copy()
    except Exception as e:
        print(f"[PDF] render: {e}")
        return QImage()
    finally:
        try:
            if doc is not None:
                doc.close()
        except Exception:
            pass


def render_pdf_page(path, page_index=0, max_w=1920):
    """Renderiza página de PDF em QPixmap. Requer pymupdf."""
    img = render_pdf_image(path, page_index, max_w=max_w)
    if img.isNull():
        return QPixmap()
    return QPixmap.fromImage(img)



def apply_cam_shape_to_image(img, shape):
    """Recorte da captura conforme formato (full/rect_h/rect_v/square/circle).
    circle → quadrado central (máscara circular é aplicada no paint).
    """
    if img is None or img.isNull():
        return img
    shape = (shape or "full") or "full"
    if shape == "full":
        return img
    w, h = int(img.width()), int(img.height())
    if w < 2 or h < 2:
        return img
    if shape == "rect_h":
        # faixa 16:9 horizontal centrada
        target_h = int(round(w * 9 / 16))
        if target_h < h and target_h > 1:
            y = (h - target_h) // 2
            return img.copy(0, y, w, target_h)
        return img
    if shape == "rect_v":
        # faixa 9:16 vertical centrada
        target_w = int(round(h * 9 / 16))
        if target_w < w and target_w > 1:
            x = (w - target_w) // 2
            return img.copy(x, 0, target_w, h)
        return img
    if shape in ("square", "circle"):
        side = min(w, h)
        x = (w - side) // 2
        y = (h - side) // 2
        return img.copy(x, y, side, side)
    return img


def paint_shaped_cam(painter, img, cx, cy, fit_w, fit_h, shape):
    """Desenha frame da câmera centrado em (cx,cy) com tamanho fit, aplicando shape.
    circle usa clip elíptico; demais usam o recorte já feito na imagem.
    """
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QPainterPath
    if img is None or img.isNull():
        return
    iw, ih = img.width(), img.height()
    if iw < 1 or ih < 1 or fit_w < 1 or fit_h < 1:
        return
    shape = (shape or "full") or "full"
    # se a imagem ainda não foi recortada, recorta agora (seguro)
    if shape != "full":
        cropped = apply_cam_shape_to_image(img, shape)
        if cropped is not None and not cropped.isNull():
            img = cropped
            iw, ih = img.width(), img.height()
    # ajusta ao fit mantendo aspect
    sc = min(fit_w / max(1, iw), fit_h / max(1, ih))
    dw, dh = max(1, int(iw * sc)), max(1, int(ih * sc))
    dx = int(cx - dw / 2)
    dy = int(cy - dh / 2)
    if shape == "circle":
        side = min(dw, dh)
        dx = int(cx - side / 2)
        dy = int(cy - side / 2)
        path = QPainterPath()
        path.addEllipse(dx, dy, side, side)
        painter.save()
        painter.setClipPath(path)
        painter.drawImage(QRect(dx, dy, side, side), img)
        painter.restore()
    else:
        painter.drawImage(QRect(dx, dy, dw, dh), img)


def normalize_playlist_thumb(pix, w=72, h=40):
    """Normaliza miniatura da playlist: canvas fixo 72x40 (16:9), letterbox preto.
    Evita ícones com tamanhos/proporções diferentes na lista.
    """
    if pix is None or pix.isNull():
        return QPixmap()
    try:
        scaled = pix.scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        out = QPixmap(w, h)
        out.fill(QColor(8, 10, 14))
        p = QPainter(out)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        x = max(0, (w - scaled.width()) // 2)
        y = max(0, (h - scaled.height()) // 2)
        p.drawPixmap(x, y, scaled)
        p.end()
        return out
    except Exception:
        try:
            return pix.scaled(w, h, Qt.KeepAspectRatio, Qt.FastTransformation)
        except Exception:
            return QPixmap()


def find_libreoffice():
    candidates = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        "soffice",
        "libreoffice",
    ]
    for c in candidates:
        if c in ("soffice", "libreoffice"):
            return c
        if os.path.isfile(c):
            return c
    return None


def convert_slides_to_pdf_libreoffice(path):
    """Converte PPT/PPTX/ODP → PDF via LibreOffice."""
    import subprocess
    lo = find_libreoffice()
    if not lo:
        return None
    out_dir = tempfile.mkdtemp(prefix="amp_slides_")
    try:
        cmd = [lo, "--headless", "--convert-to", "pdf", "--outdir", out_dir, path]
        flags = 0
        if sys.platform == "win32":
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.run(cmd, timeout=120, check=False, creationflags=flags,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        pdf_path = os.path.join(out_dir, Path(path).stem + ".pdf")
        if os.path.isfile(pdf_path):
            return pdf_path
    except Exception as e:
        print(f"[SLIDE] LibreOffice: {e}")
    return None


def convert_slides_to_pdf_powerpoint(path):
    """Converte PPT/PPTX → PDF via Microsoft PowerPoint (Windows)."""
    if sys.platform != "win32":
        return None
    out_dir = tempfile.mkdtemp(prefix="amp_ppt_")
    abs_ppt = str(Path(path).resolve())
    abs_pdf = str(Path(out_dir) / (Path(path).stem + ".pdf"))
    # tenta pywin32
    try:
        import win32com.client
        app = win32com.client.Dispatch("PowerPoint.Application")
        try:
            app.Visible = 1
        except Exception:
            pass
        pres = app.Presentations.Open(abs_ppt, WithWindow=False)
        pres.SaveAs(abs_pdf, 32)  # ppSaveAsPDF
        pres.Close()
        app.Quit()
        if os.path.isfile(abs_pdf):
            return abs_pdf
    except Exception as e:
        print(f"[SLIDE] PowerPoint/pywin32: {e}")
    # tenta comtypes
    try:
        import comtypes.client
        app = comtypes.client.CreateObject("PowerPoint.Application")
        try:
            app.Visible = 1
        except Exception:
            pass
        pres = app.Presentations.Open(abs_ppt, WithWindow=False)
        pres.SaveAs(abs_pdf, 32)
        pres.Close()
        app.Quit()
        if os.path.isfile(abs_pdf):
            return abs_pdf
    except Exception as e:
        print(f"[SLIDE] PowerPoint/comtypes: {e}")
    return None


def convert_slides_to_pdf(path):
    """LibreOffice primeiro; no Windows tenta PowerPoint em seguida."""
    pdf = convert_slides_to_pdf_libreoffice(path)
    if pdf:
        return pdf
    return convert_slides_to_pdf_powerpoint(path)


def app_base_dir():
    """Pasta base do app: .py em dev, ou _MEIPASS / pasta do exe no PyInstaller."""
    if getattr(sys, "frozen", False):
        # one-folder: dados ao lado do exe; one-file: extrai em _MEIPASS
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def resource_path(*parts):
    """Localiza recurso (logo/ico) em dev e no executável empacotado."""
    base = app_base_dir()
    candidates = [
        base.joinpath(*parts),
        Path(__file__).resolve().parent.joinpath(*parts) if not getattr(sys, "frozen", False) else base.joinpath(*parts),
        Path.cwd().joinpath(*parts),
        Path.home() / "Documents" / "A_Media_Presenter" / Path(*parts).name,
    ]
    # dedupe
    seen = set()
    for p in candidates:
        try:
            key = str(p.resolve()) if p.exists() else str(p)
        except Exception:
            key = str(p)
        if key in seen:
            continue
        seen.add(key)
        if p.is_file():
            return p
    return base.joinpath(*parts)


def downloads_dir():

    """Pasta dedicada a downloads (não mistura com o core do VLC)."""
    d = Path.home() / "Documents" / "A_Media_Presenter" / "Downloads"
    d.mkdir(parents=True, exist_ok=True)
    return d


def vmilk_config_path():
    d = Path.home() / "Documents" / "A_Media_Presenter"
    d.mkdir(parents=True, exist_ok=True)
    return d / "config.json"


def load_vmilk_config():
    p = vmilk_config_path()
    if p.is_file():
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_vmilk_config(data: dict):
    p = vmilk_config_path()
    cur = load_vmilk_config()
    cur.update(data)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(cur, f, indent=2, ensure_ascii=False)


def emergency_project_path():
    d = Path.home() / "Documents" / "A_Media_Presenter" / "Projetos"
    d.mkdir(parents=True, exist_ok=True)
    return d / "EMERGENCY_autosave.json"


def install_crash_guards(studio_getter):
    """sys.excepthook + atexit: tenta salvar o projeto antes de cair."""
    import atexit
    import traceback

    def _try_save(reason="crash"):
        try:
            studio = studio_getter() if callable(studio_getter) else None
            if studio is None:
                return
            if hasattr(studio, "_emergency_save"):
                studio._emergency_save(reason=reason)
        except Exception as e:
            print(f"[emergency-save] {e}")

    _prev = sys.excepthook

    def _hook(etype, value, tb):
        try:
            _try_save("exception")
        except Exception:
            pass
        try:
            traceback.print_exception(etype, value, tb)
        except Exception:
            pass
        if _prev and _prev is not _hook:
            try:
                _prev(etype, value, tb)
            except Exception:
                pass

    sys.excepthook = _hook
    atexit.register(lambda: _try_save("exit"))



def _find_ytdlp_cmd():
    """Localiza yt-dlp SEM relançar o próprio A Media Presenter (nunca o .exe do app)."""
    import shutil
    import subprocess

    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0

    # yt-dlp empacotado junto do app (build congelada: _MEIPASS / pasta do exe)
    _folders = []
    _meipass = getattr(sys, "_MEIPASS", None)
    if _meipass:
        _folders.append(Path(_meipass))
    try:
        _folders.append(Path(sys.executable).resolve().parent)
    except Exception:
        pass
    try:
        _folders.append(Path(__file__).resolve().parent)
    except Exception:
        pass
    _folders.append(Path.home() / "Documents" / "A_Media_Presenter")
    for _folder in _folders:
        for _name in ("yt-dlp.exe", "yt-dlp"):
            _cand = _folder / _name
            try:
                if _cand.is_file():
                    return [str(_cand)]
            except Exception:
                pass

    for name in ("yt-dlp", "yt-dlp.exe"):
        p = shutil.which(name)
        if p:
            return [p]

    pythons = []
    if not getattr(sys, "frozen", False):
        pythons.append(sys.executable)
    for name in ("python", "python3", "py"):
        p = shutil.which(name)
        if p and p not in pythons:
            pythons.append(p)

    for py in pythons:
        low = Path(py).name.lower()
        if any(x in low for x in ("vmilk", "studio", "ta_ai", "modulo", "a_media", "presenter")):
            continue
        try:
            r = subprocess.run(
                [py, "-m", "yt_dlp", "--version"],
                capture_output=True, text=True, timeout=20, creationflags=flags,
            )
            if r.returncode == 0:
                return [py, "-m", "yt_dlp"]
        except Exception:
            continue
    return None


class OllamaAssistenteWorker(QThread):
    """Worker isolado para o Ollama: a IA roda em segundo plano e não trava PGM/TELÃO/UI."""

    resposta_pronta = Signal(str)
    falhou = Signal(str)

    def __init__(self, prompt_usuario, modelo="llama3.2", parent=None):
        super().__init__(parent)
        self.prompt = str(prompt_usuario or "").strip()
        self.modelo = str(modelo or "llama3.2").strip() or "llama3.2"

    def run(self):
        try:
            import ollama
        except ImportError:
            self.falhou.emit("Biblioteca 'ollama' não encontrada.\nInstale com: pip install ollama")
            return
        if not self.prompt:
            self.falhou.emit("O pedido está vazio.")
            return
        try:
            r = ollama.chat(
                model=self.modelo,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Você é um assistente de transmissão e projeção. "
                            "Responda em português, com textos curtos, limpos e diretos, "
                            "prontos para exibir em telão ou legenda. Sem explicações extras."
                        ),
                    },
                    {"role": "user", "content": self.prompt},
                ],
            )
            self.resposta_pronta.emit(str(r["message"]["content"]).strip())
        except Exception as e:
            self.falhou.emit(
                "Não consegui falar com o Ollama.\n"
                "Confira se o aplicativo Ollama está aberto e se o modelo "
                f"'{self.modelo}' foi baixado (ollama pull {self.modelo}).\n\nDetalhe: {e}"
            )


class YtDownloadWorker(QThread):
    """Download via yt-dlp: YouTube, Vimeo, TikTok, Instagram, Facebook, X e outros públicos."""

    progress = Signal(str, float)
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, url, out_dir=None, parent=None):
        super().__init__(parent)
        self.url = (url or "").strip()
        self.out_dir = str(out_dir or downloads_dir())
        self._cancel = False
        self._proc = None

    def cancel(self):
        self._cancel = True
        self._kill_proc()

    def _kill_proc(self):
        """Encerra yt-dlp (e o ffmpeg filho via pipe) sem deixar órfão."""
        proc = self._proc
        if proc is None:
            return
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
                    try:
                        proc.wait(timeout=3)
                    except Exception:
                        pass
        except Exception as e:
            print("[yt cancel]", e)

    def run(self):
        import subprocess
        import re
        if not self.url:
            self.failed.emit("Cole um link público (YouTube, Vimeo, TikTok, Instagram, Facebook, X/Twitter, etc.).")
            return
        if not self.url.lower().startswith(("http://", "https://")):
            self.failed.emit("Link inválido: cole um endereço http:// ou https:// completo.")
            return
        cmd_base = _find_ytdlp_cmd()
        if not cmd_base:
            self.failed.emit(
                "yt-dlp não encontrado.\n\nInstale e tente de novo:\n\n"
                "  python -m pip install -U yt-dlp\n\n"
                "Opcional: ffmpeg no PATH (melhor qualidade)."
            )
            return
        Path(self.out_dir).mkdir(parents=True, exist_ok=True)
        before = {str(p.resolve()) for p in Path(self.out_dir).glob("*") if p.is_file()}
        # Prioriza ≥1080p; se não houver, o melhor disponível
        outtmpl = str(Path(self.out_dir) / "%(title).80s [%(id)s].%(ext)s")
        cmd = list(cmd_base)
        _ffmpeg = find_ffmpeg()
        if _ffmpeg:
            # yt-dlp usa o ffmpeg p/ juntar vídeo+áudio (merge) — aponta o nosso
            cmd += ["--ffmpeg-location", str(Path(_ffmpeg).parent)]
        cmd += [
            "--no-playlist",
            "--newline",
            "--retries", "8",
            "--fragment-retries", "8",
            "-S", "res:1080,ext:mp4:m4a",
            "-f", "bv*+ba/b",
            "--merge-output-format", "mp4",
            "-o", outtmpl,
            "--no-mtime",
            "--", self.url,
        ]
        flags = 0
        if sys.platform == "win32":
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.progress.emit("Iniciando download…", 1.0)
        try:
            self._proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=flags,
            )
            pct_re = re.compile(r"(\d{1,3}(?:\.\d+)?)%")
            for line in self._proc.stdout:
                if self._cancel:
                    self._kill_proc()
                    self.failed.emit("Download cancelado.")
                    return
                line = (line or "").strip()
                if not line:
                    continue
                m = pct_re.search(line)
                if m:
                    try:
                        p = float(m.group(1))
                    except Exception:
                        p = 0.0
                    self.progress.emit(f"Baixando… {p:.1f}%", p)
                elif "Destination" in line or "Merging" in line or "Downloading" in line:
                    self.progress.emit(line[:120], max(5.0, 0.0))
            rc = self._proc.wait()
            if self._cancel:
                self.failed.emit("Download cancelado.")
                return
            if rc != 0:
                self.failed.emit(
                    f"yt-dlp terminou com erro (código {rc}).\n"
                    "Verifique o link ou atualize: pip install -U yt-dlp"
                )
                return
            # arquivo novo na pasta
            after = list(Path(self.out_dir).glob("*"))
            candidates = []
            for p in after:
                if not p.is_file():
                    continue
                if p.suffix.lower() not in VIDEO_EXTS and p.suffix.lower() not in {".mp4", ".mkv", ".webm", ".m4a"}:
                    continue
                rp = str(p.resolve())
                if rp not in before and p.stat().st_size > 1024:
                    candidates.append(p)
            if not candidates:
                # Sem arquivo novo: provavelmente já existia na pasta.
                # NÃO pegar "o vídeo mais recente qualquer" (vídeo errado).
                self.failed.emit(
                    "Nenhum arquivo novo foi baixado (o vídeo pode já estar na pasta de downloads). "
                    "Confira a pasta ou apague o arquivo antigo e tente de novo.")
                return
            # prefere mp4
            candidates.sort(key=lambda p: (0 if p.suffix.lower() == ".mp4" else 1, -p.stat().st_mtime))
            found = str(candidates[0].resolve())
            self.progress.emit("Concluído", 100.0)
            self.finished_ok.emit(found)
        except Exception as e:
            if self._cancel:
                self.failed.emit("Download cancelado.")
            else:
                self.failed.emit(f"Erro no download:\n{e}")
        finally:
            self._proc = None




class SlideConvertWorker(QThread):
    """Converte PPT/PPTX/ODP → PDF fora da UI thread."""
    finished_ok = Signal(str, str)  # original_path, pdf_path
    failed = Signal(str, str)       # original_path, message

    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path = path

    def run(self):
        try:
            pdf = convert_slides_to_pdf(self.path)
            if pdf and os.path.isfile(pdf):
                self.finished_ok.emit(self.path, pdf)
            else:
                self.failed.emit(self.path, "Conversão falhou (LibreOffice/PowerPoint)")
        except Exception as e:
            self.failed.emit(self.path, str(e))


def msg_box(parent, kind, title, text):
    """QMessageBox legível (fundo escuro, texto claro)."""
    box = QMessageBox(parent)
    box.setWindowTitle(str(title))
    box.setText(str(text))
    if kind == "warn":
        box.setIcon(QMessageBox.Warning)
    elif kind == "crit":
        box.setIcon(QMessageBox.Critical)
    elif kind == "ask":
        box.setIcon(QMessageBox.Question)
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        box.setDefaultButton(QMessageBox.No)
    else:
        box.setIcon(QMessageBox.Information)
    box.setStyleSheet(
        "QMessageBox{background:#1A1525;}"
        "QLabel{color:#F0F0F0; min-width:320px; font-size:13px;}"
        "QPushButton{background:#3A2A5A;color:#FFCC66;border:1px solid #7B5CBF;"
        "border-radius:6px;padding:6px 16px;font-weight:bold;min-width:72px;}"
        "QPushButton:hover{background:#5A3A8A;}"
    )
    return box.exec()

# ============================================================
# MÓDULO 3 — CRONÔMETRO / RELÓGIO (independente do VLC)
# ============================================================

CRONO_COLOR_CYCLE = [
    "#00FFCC", "#FFFFFF", "#FF0000", "#00FF00", "#0000FF",
    "#FFFF00", "#FF00FF", "#00FFFF", "#000000", "#FFA500",
    "#FF69B4", "#800080", "#32CD32", "#40E0D0", "#4B0082",
    "#FFD700", "#C0C0C0", "#FF4444", "#3A8CFF", "#AAFF00",
]



class ThumbWorker(QThread):
    """Miniaturas e duração fora da thread da GUI (fila única, cancelável).

    Jobs: "video" (duração via MPV auxiliar + snapshot via ffmpeg),
    "still" (imagem/PDF → QImage) e "input" (capa do tile de input).
    O resultado volta pelo sinal `done` (dict) para a GUI aplicar nos
    widgets — nenhum widget é tocado daqui. `busy_check` (opcional)
    adia o início de cada job enquanto os decks estiverem em operação
    crítica (TAKE/CUT/load), como era antes.
    """

    done = Signal(object)

    def __init__(self, busy_check=None, parent=None):
        super().__init__(parent)
        self._busy_check = busy_check
        self._cond = threading.Condition()
        self._queue = collections.deque()
        self._stop = False
        self._gen = 0

    def enqueue(self, job):
        with self._cond:
            job = dict(job)
            job["gen"] = self._gen
            self._queue.append(job)
            self._cond.notify()

    def cancel_pending(self):
        """Descarta os jobs ainda na fila (troca de projeto/fechamento).
        O job em execução termina, mas o resultado sai com geração antiga
        e a GUI o ignora."""
        with self._cond:
            self._gen += 1
            self._queue.clear()
            self._cond.notify_all()
        return self._gen

    @property
    def generation(self):
        return self._gen

    def stop(self):
        with self._cond:
            self._stop = True
            self._queue.clear()
            self._cond.notify_all()

    def run(self):
        while True:
            with self._cond:
                while not self._queue and not self._stop:
                    self._cond.wait(0.5)
                if self._stop:
                    return
                job = self._queue.popleft()
            # Cede enquanto os decks estão em operação crítica (teto ~30s
            # para a miniatura não ficar presa para sempre).
            waited = 0.0
            while self._busy_check is not None and waited < 30.0:
                try:
                    if not self._busy_check():
                        break
                except Exception:
                    break
                with self._cond:
                    if self._stop:
                        return
                    self._cond.wait(0.15)
                waited += 0.15
            try:
                self._run_job(job)
            except Exception as e:
                print("[thumb worker]", e)
                self.done.emit({**job, "error": str(e), "final": True})

    def _run_job(self, job):
        kind = job.get("type")
        if kind == "video":
            self._job_video(job)
        elif kind == "still":
            self._job_still(job)
        elif kind == "input":
            self._job_input(job)

    def _job_video(self, job):
        """Duração (MPV auxiliar) + snapshot (ffmpeg), sem travar a GUI."""
        path = job["path"]
        base = split_media_ref(path)[0]
        duration_ms = 0
        thumb_path = None
        if not base or not os.path.isfile(base):
            self.done.emit({**job, "duration_ms": 0, "thumb_path": None, "final": True})
            return
        aux = None
        try:
            aux = create_mpv_aux()
            if aux is not None:
                try:
                    aux.play(base)
                except Exception as e:
                    print("[thumb aux play]", e)
                    aux = None
            if aux is not None:
                # espera duração (metadados), dormindo nesta thread
                for _ in range(60):
                    try:
                        d = aux.duration
                        if d is not None and float(d) > 0:
                            duration_ms = int(float(d) * 1000)
                            break
                    except Exception:
                        pass
                    time.sleep(0.02)
        finally:
            try:
                if aux is not None:
                    aux.terminate()
            except Exception:
                pass
        if duration_ms > 0:
            # duração primeiro: a playlist já mostra o tempo
            self.done.emit({**job, "duration_ms": duration_ms,
                            "thumb_path": None, "final": False})
        ffmpeg = find_ffmpeg()
        if ffmpeg:
            fd, tmp = tempfile.mkstemp(suffix=".png")
            os.close(fd)
            try:
                import subprocess
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
                tsec = 0.5
                if duration_ms > 2000:
                    tsec = min(2.0, max(0.4, duration_ms / 20000.0))
                r = subprocess.run(
                    [ffmpeg, "-y", "-ss", str(tsec), "-i", base,
                     "-frames:v", "1", "-vf",
                     "scale=160:90:force_original_aspect_ratio=decrease", tmp],
                    capture_output=True, timeout=8, creationflags=flags,
                )
                if r.returncode == 0 and os.path.isfile(tmp) and os.path.getsize(tmp) > 80:
                    thumb_path = tmp
                else:
                    os.remove(tmp)
            except Exception as e:
                print("[thumb ffmpeg]", e)
                try:
                    os.remove(tmp)
                except Exception:
                    pass
        self.done.emit({**job, "duration_ms": duration_ms,
                        "thumb_path": thumb_path, "final": True})

    def _job_still(self, job):
        path = job["path"]
        kind = media_kind(path)
        base, page = split_media_ref(path)
        img = QImage()
        if kind == "image":
            img = QImage(base)
            if not img.isNull() and img.width() > 320:
                img = img.scaledToWidth(320, Qt.SmoothTransformation)
        elif kind in ("pdf", "slide"):
            img = render_pdf_image(base, page or 0, max_w=160)
        self.done.emit({**job, "image": img, "final": True})

    def _job_input(self, job):
        path = job["path"]
        kind = job.get("kind") or media_kind(path)
        base, page = split_media_ref(path)
        img = QImage()
        if kind == "image":
            img = QImage(base)
            if not img.isNull() and img.width() > 480:
                img = img.scaledToWidth(480, Qt.SmoothTransformation)
        elif kind == "video":
            img = self._video_frame_image(base)
        elif kind in ("pdf", "slide"):
            img = render_pdf_image(base, page or 0, max_w=240)
        self.done.emit({**job, "image": img, "final": True})

    @staticmethod
    def _video_frame_image(path):
        """1 frame do vídeo via OpenCV → QImage (capa do tile de input)."""
        if not CV2_OK:
            return QImage()
        cap = None
        try:
            cap = cv2.VideoCapture(str(path))
            if cap is None or not cap.isOpened():
                return QImage()
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 25) or 25.0
            target = min(int(fps * 1.0), max(0, total - 1)) if total > 5 else 0
            if target > 0:
                cap.set(cv2.CAP_PROP_POS_FRAMES, target)
            ok, frame = cap.read()
            if not ok or frame is None:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, frame = cap.read()
            if ok and frame is not None:
                ok2, buf = cv2.imencode(".jpg", frame,
                                        [int(cv2.IMWRITE_JPEG_QUALITY), 85])
                if ok2:
                    return QImage.fromData(bytes(buf), "JPG")
        except Exception as e:
            print("[inputs frame cv2]", e)
        finally:
            try:
                if cap is not None:
                    cap.release()
            except Exception:
                pass
        return QImage()


class CronoPreviewWidget(QWidget):
    """Mini preview na aba: arrastar posição, scroll = tamanho. Espelha a projeção."""

    def __init__(self, studio, parent=None):
        super().__init__(parent)
        self.studio = studio
        self.setMinimumSize(200, 130)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setStyleSheet("background:#05080C; border:1px solid #2A4050; border-radius:6px;")
        self.setCursor(Qt.SizeAllCursor)
        self.setToolTip("Arraste para posicionar · Scroll para tamanho")
        self._drag = None
        self._aspect = 16 / 9.0
        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self.update)
        self._timer.start()

    def _norm_pos(self, which):
        s = self.studio
        if which == "crono":
            p = getattr(s, "pos_crono_n", None)
            return (float(p[0]), float(p[1])) if p else (0.5, 0.50)
        p = getattr(s, "pos_rel_n", None)
        return (float(p[0]), float(p[1])) if p else (0.5, 0.68)

    def _set_norm_pos(self, which, nx, ny):
        nx = max(0.05, min(0.95, nx))
        ny = max(0.08, min(0.92, ny))
        if which == "crono":
            self.studio.pos_crono_n = (nx, ny)
        else:
            self.studio.pos_rel_n = (nx, ny)
        self.studio._apply_norm_positions()

    def _frame_geom(self):
        """Geometria da área de vídeo dentro do box.

        aspect > 0  → letterbox na proporção (PVW/PGM 16:9)
        aspect <= 0 → preenche 100% (TELÃO) — evita escala/zoom errado
        """
        f = getattr(self, "_frame", None)
        if f:
            return f
        W, H = max(1, self.width()), max(1, self.height())
        ar = float(getattr(self, "_aspect", 0) or 0)
        if ar <= 0.01:
            # TELÃO / fill total
            return (0, 0, W, H)
        # PVW/PGM: mantém proporção com pequena margem
        if W / max(1.0, float(H)) > ar:
            fh = max(1, H - 16)
            fw = max(1, int(fh * ar))
        else:
            fw = max(1, W - 16)
            fh = max(1, int(fw / ar))
        return (W - fw) // 2, (H - fh) // 2, fw, fh

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        pos = event.position() if hasattr(event, "position") else event.pos()
        x, y = float(pos.x()), float(pos.y())
        fx, fy, fw, fh = self._frame_geom()
        if fw < 1 or fh < 1:
            return
        lx, ly = x - fx, y - fy
        cx, cy = self._norm_pos("crono")
        rx, ry = self._norm_pos("rel")
        dc = (lx - cx * fw) ** 2 + (ly - cy * fh) ** 2
        dr = (lx - rx * fw) ** 2 + (ly - ry * fh) ** 2
        which = "crono" if dc <= dr else "rel"
        nx, ny = self._norm_pos(which)
        self._drag = (which, lx - nx * fw, ly - ny * fh)
        event.accept()

    def mouseMoveEvent(self, event):
        if self._drag is None:
            return
        which, ox, oy = self._drag
        pos = event.position() if hasattr(event, "position") else event.pos()
        fx, fy, fw, fh = self._frame_geom()
        if fw < 1 or fh < 1:
            return
        lx, ly = float(pos.x()) - fx, float(pos.y()) - fy
        self._set_norm_pos(which, (lx - ox) / fw, (ly - oy) / fh)
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event):
        self._drag = None
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        s = self.studio
        delta = 8 if event.angleDelta().y() > 0 else -8
        s.tam_fonte_crono = max(24, min(400, int(s.tam_fonte_crono) + delta))
        s.tam_fonte_relogio = max(16, min(300, int(s.tam_fonte_relogio) + delta))
        try:
            s.spin_fonte_crono.blockSignals(True)
            s.spin_fonte_rel.blockSignals(True)
            s.spin_fonte_crono.setValue(s.tam_fonte_crono)
            s.spin_fonte_rel.setValue(s.tam_fonte_relogio)
            s.spin_fonte_crono.blockSignals(False)
            s.spin_fonte_rel.blockSignals(False)
        except Exception:
            pass
        self.update()
        s._refresh_crono_outputs()
        event.accept()

    def paintEvent(self, event):
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setRenderHint(QPainter.SmoothPixmapTransform, True)
            p.fillRect(self.rect(), QColor("#12161C"))
            s = self.studio
            if s is None:
                return
            W, H = max(1, self.width()), max(1, self.height())
            img = QImage(CRONO_CANVAS_W, CRONO_CANVAS_H, QImage.Format_ARGB32_Premultiplied)
            img.setDevicePixelRatio(1.0)
            img.fill(QColor(0, 0, 0).rgb())
            ip = QPainter(img)
            try:
                _paint_crono_scene_1080(s, ip, CRONO_CANVAS_W, CRONO_CANVAS_H)
            finally:
                ip.end()
            ox, oy, dw, dh = _letterbox_rect(W, H, 16 / 9.0)
            p.drawImage(QRect(ox, oy, dw, dh), img)
            p.setPen(QPen(QColor("#AA4444" if getattr(s, "crono_expired_active", False) else "#3A5568"), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRect(ox, oy, dw, dh)
            p.setPen(QColor("#5A6570"))
            p.setFont(QFont("Segoe UI", 8))
            tag = "PVW 16:9  ·  TEMPO ESGOTADO" if getattr(s, "crono_expired_active", False) else "PVW 16:9  ·  arraste · scroll · sem vazamento"
            p.drawText(ox + 8, oy + dh - 8, tag)
            self._frame = (ox, oy, dw, dh)
        except Exception as e:
            print("[CronoPreview paint]", e)



class DigitoCronometro(QLabel):
    """Dígito clicável: metade superior +peso, inferior −peso (formato do código antigo).
    Scroll do mouse também ajusta o valor deste dígito."""

    def __init__(self, peso, owner, parent=None):
        super().__init__("0", parent)
        self.peso = int(peso)
        self.owner = owner
        # Tamanho legível — dígito completo sem corte
        self.setFixedSize(64, 88)
        self.setAlignment(Qt.AlignCenter)
        self.setFont(QFont("Consolas", 40, QFont.Bold))
        self.setStyleSheet(
            "color:#00FFCC; background:#0A1218; border:2px solid #1A3A40; border-radius:8px;"
            "padding:2px;"
        )
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Clique em cima: +  ·  Clique embaixo: −  ·  Scroll: ±")

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        y = event.position().y() if hasattr(event, "position") else event.y()
        if y < self.height() / 2:
            self.owner.total_seconds = min(5999, self.owner.total_seconds + self.peso)
        else:
            self.owner.total_seconds = max(0, self.owner.total_seconds - self.peso)
        self.owner.atualizar_texto_cronometro()

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta > 0:
            self.owner.total_seconds = min(5999, self.owner.total_seconds + self.peso)
        elif delta < 0:
            self.owner.total_seconds = max(0, self.owner.total_seconds - self.peso)
        self.owner.atualizar_texto_cronometro()
        event.accept()


class CronoOverlayWindow(QWidget):
    """Overlay transparente arrastável — sem fundo preto; ESC fecha."""

    def __init__(self, studio):
        super().__init__(None)
        self.studio = studio
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.SizeAllCursor)
        self._drag_offset = None
        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self.update)
        self._timer.start()
        self.resize(900, 320)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self._drag_offset = gp - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            self.move(gp - self._drag_offset)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        # salva posição relativa 0–1 no studio
        try:
            screens = QGuiApplication.screens()
            idx = self.studio.combo_saida_crono.currentData() if self.studio else 0
            if screens and idx is not None:
                geo = screens[min(int(idx), len(screens) - 1)].geometry()
                self.studio.pos_overlay_rel = QPoint(
                    max(0, self.x() - geo.x()),
                    max(0, self.y() - geo.y()),
                )
        except Exception:
            pass
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            try:
                self.studio.btn_crono_overlay.setChecked(False)
            except Exception:
                self.hide()
        else:
            super().keyPressEvent(e)

    def wheelEvent(self, event):
        """Scroll = tamanho da fonte (como no código antigo)."""
        s = self.studio
        if s is None:
            return
        delta = 6 if event.angleDelta().y() > 0 else -6
        s.tam_fonte_crono = max(24, min(400, int(s.tam_fonte_crono) + delta))
        s.tam_fonte_relogio = max(16, min(300, int(s.tam_fonte_relogio) + delta))
        try:
            s.spin_fonte_crono.blockSignals(True)
            s.spin_fonte_rel.blockSignals(True)
            s.spin_fonte_crono.setValue(s.tam_fonte_crono)
            s.spin_fonte_rel.setValue(s.tam_fonte_relogio)
            s.spin_fonte_crono.blockSignals(False)
            s.spin_fonte_rel.blockSignals(False)
        except Exception:
            pass
        self.update()
        event.accept()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        s = self.studio
        if s is None:
            return
        cor = QColor(getattr(s, "crono_cor", "#00FFCC") or "#00FFCC")
        pos_c = getattr(s, "pos_cronometro", QPoint(40, 40))
        pos_r = getattr(s, "pos_relogio", QPoint(40, 140))
        if getattr(s, "overlay_mostrar_cron", False):
            font = QFont("Consolas", max(24, int(getattr(s, "tam_fonte_crono", 72))))
            font.setBold(True)
            p.setFont(font)
            p.setPen(cor)
            p.drawText(pos_c, s.obter_tempo_formatado())
        if getattr(s, "overlay_mostrar_rel", False):
            font = QFont("Consolas", max(18, int(getattr(s, "tam_fonte_relogio", 48))))
            font.setBold(True)
            p.setFont(font)
            p.setPen(cor)
            p.drawText(pos_r, QTime.currentTime().toString("HH:mm:ss"))



def _letterbox_rect(win_w, win_h, ar=16/9.0):
    """(ox, oy, dw, dh) para conteúdo 16:9 dentro da janela."""
    win_w, win_h = max(1, int(win_w)), max(1, int(win_h))
    if win_w / float(win_h) > ar:
        dh, dw = win_h, int(win_h * ar)
    else:
        dw, dh = win_w, int(win_w / ar)
    return (win_w - dw) // 2, (win_h - dh) // 2, dw, dh


def _fit_font_px(text, max_w, max_h, family="Consolas", bold=True, start_px=200, min_px=18):
    """Reduz pixel size até o texto caber em max_w x max_h (sem vazar)."""
    text = str(text or "")
    if not text:
        return min_px
    px = max(min_px, int(start_px))
    while px > min_px:
        f = QFont(family)
        if bold:
            f.setBold(True)
        f.setPixelSize(px)
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(text)
        th = fm.height()
        if tw <= max_w and th <= max_h:
            return px
        px -= 2
    return min_px


def _draw_text_clamped(painter, text, color, family, px, nx, ny, box_x, box_y, box_w, box_h, margin=12):
    """Desenha texto centrado em (nx,ny) normalizado dentro do box, sem sair das bordas."""
    text = str(text or "")
    if not text:
        return
    max_w = max(8, int(box_w - 2 * margin))
    max_h = max(8, int(box_h - 2 * margin))
    px = _fit_font_px(text, max_w, max_h, family, True, max(14, int(px)), 14)
    f = QFont(family)
    f.setBold(True)
    f.setPixelSize(max(12, int(px)))
    painter.setFont(f)
    painter.setPen(QColor(color))
    fm = painter.fontMetrics()
    tw, th = fm.horizontalAdvance(text), fm.height()
    cx = box_x + float(nx) * box_w
    cy = box_y + float(ny) * box_h
    x = int(cx - tw / 2)
    y = int(cy - th / 2)
    x = max(box_x + margin, min(box_x + box_w - margin - tw, x))
    y = max(box_y + margin, min(box_y + box_h - margin - th, y))
    painter.drawText(x, y + fm.ascent(), text)


def _paint_crono_scene_1080(s, painter, w=CRONO_CANVAS_W, h=CRONO_CANVAS_H):
    """Cena lógica 1920×1080: números nunca vazam; TEMPO ESGOTADO em tela vermelha."""
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.TextAntialiasing, True)
    expired = bool(getattr(s, "crono_expired_active", False))
    if expired:
        painter.fillRect(0, 0, w, h, QColor(90, 10, 10))
        # título
        msg = "TEMPO ESGOTADO"
        _draw_text_clamped(
            painter, msg, "#FFEEEE", "Segoe UI",
            int(h * 0.12), 0.5, 0.36, 0, 0, w, h, 32,
        )
        over = max(0, int(getattr(s, "crono_overtime_sec", 0) or 0))
        over_txt = f"+{over // 60:02d}:{over % 60:02d}"
        _draw_text_clamped(
            painter, over_txt, "#FFCC66", "Consolas",
            int(h * 0.14), 0.5, 0.54, 0, 0, w, h, 32,
        )
        foot = f"TEMPO EXCEDIDO  ·  ATRASO  +{over // 60:02d}:{over % 60:02d}"
        f = QFont("Segoe UI")
        f.setBold(True)
        f.setPixelSize(max(22, int(h * 0.038)))
        painter.setFont(f)
        painter.setPen(QColor("#FFAA77"))
        fm = painter.fontMetrics()
        tw = fm.horizontalAdvance(foot)
        painter.drawText(int((w - tw) / 2), h - max(28, int(h * 0.04)), foot)
        return

    painter.fillRect(0, 0, w, h, QColor(0, 0, 0))
    cor = QColor(getattr(s, "crono_cor", "#00FFCC") or "#00FFCC")
    cx, cy = getattr(s, "pos_crono_n", (0.5, 0.48))
    rx, ry = getattr(s, "pos_rel_n", (0.5, 0.68))
    show_c = bool(getattr(s, "saida_mostrar_cron", True) or getattr(s, "overlay_mostrar_cron", True))
    show_r = bool(getattr(s, "saida_mostrar_rel", True) or getattr(s, "overlay_mostrar_rel", True))
    if show_c:
        txt = s.obter_tempo_formatado() if hasattr(s, "obter_tempo_formatado") else "00:00"
        req = int(getattr(s, "tam_fonte_crono", 140) or 140)
        _draw_text_clamped(painter, txt, cor.name(), "Consolas", req, cx, cy, 0, 0, w, h, 24)
    if show_r:
        try:
            txt = QTime.currentTime().toString("HH:mm:ss")
        except Exception:
            txt = "--:--:--"
        req = int(getattr(s, "tam_fonte_relogio", 80) or 80)
        _draw_text_clamped(painter, txt, cor.name(), "Consolas", req, rx, ry, 0, 0, w, h, 24)


def _crono_letterbox_image(painter, widget_w, widget_h, img):
    """Desenha a cena 16:9 com letterbox; devolve o retângulo útil."""
    ox, oy, dw, dh = _letterbox_rect(widget_w, widget_h, 16 / 9.0)
    painter.drawImage(__import__("PySide6.QtCore", fromlist=["QRect"]).QRect(ox, oy, dw, dh), img)
    return ox, oy, dw, dh


class CronoOutputWindow(QWidget):
    """Saída dedicada em monitor externo (independente do TELÃO). Fundo preto ou transparente."""

    def __init__(self, studio, monitor_idx=0):
        super().__init__(None)
        self.studio = studio
        self._monitor_idx = int(monitor_idx)
        self.setWindowTitle(f"A Media Presenter — Cronômetro · Monitor {self._monitor_idx + 1}")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self._transparent = False
        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self.update)
        self._timer.start()

    def set_transparent_mode(self, enabled: bool):
        self._transparent = bool(enabled)
        self.setAttribute(Qt.WA_TranslucentBackground, self._transparent)
        if not self._transparent:
            self.setStyleSheet("background:#000;")
        else:
            self.setStyleSheet("background: transparent;")

    def move_to_monitor(self, idx: int):
        screens = QGuiApplication.screens()
        if not screens:
            return False
        idx = max(0, min(int(idx), len(screens) - 1))
        self._monitor_idx = idx
        geo = screens[idx].geometry()
        self.setWindowTitle(f"A Media Presenter — Cronômetro · Monitor {idx + 1}")
        try:
            self.setScreen(screens[idx])
        except Exception:
            pass
        self.setGeometry(geo)
        self.show()
        self.raise_()
        return True

    def paintEvent(self, event):
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setRenderHint(QPainter.SmoothPixmapTransform, True)
            s = self.studio
            if s is None:
                return
            Ww, Hh = max(1, self.width()), max(1, self.height())
            if getattr(self, "_transparent", False) and not getattr(s, "crono_expired_active", False):
                p.fillRect(self.rect(), QColor(0, 0, 0, 0))
            else:
                p.fillRect(self.rect(), QColor(0, 0, 0))
            img = QImage(CRONO_CANVAS_W, CRONO_CANVAS_H, QImage.Format_ARGB32_Premultiplied)
            img.setDevicePixelRatio(1.0)
            img.fill(QColor(0, 0, 0, 0).rgba())
            ip = QPainter(img)
            try:
                _paint_crono_scene_1080(s, ip, CRONO_CANVAS_W, CRONO_CANVAS_H)
            finally:
                ip.end()
            ox, oy, dw, dh = _letterbox_rect(Ww, Hh, 16 / 9.0)
            p.drawImage(QRect(ox, oy, dw, dh), img)
        except Exception as e:
            print("[CronoOutput paint]", e)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            try:
                self.studio.fechar_todas_saidas_crono()
            except Exception:
                self.hide()
        else:
            super().keyPressEvent(e)


class DeckCronoLayer(QWidget):
    """Camada transparente sobre PVW ou PGM (não mexe no VLC). role='pvw'|'pgm'|'telao'."""

    def __init__(self, studio, role="pgm", parent=None):
        super().__init__(parent)
        self.studio = studio
        self.role = role
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("background: transparent;")
        self.hide()
        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self.update)
        self._timer.start()

    def _enabled(self):
        s = self.studio
        if self.role == "pvw":
            return bool(getattr(s, "pvw_overlay_crono", False))
        if self.role == "pgm":
            return bool(getattr(s, "pgm_overlay_crono", False))
        if self.role == "telao":
            return bool(getattr(s, "telao_overlay_crono", False))
        return False

    def paintEvent(self, event):
        if not self._enabled():
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        s = self.studio
        cor = QColor(getattr(s, "crono_cor", "#00FFCC") or "#00FFCC")
        w, h = max(1, self.width()), max(1, self.height())
        # tamanho generoso e proporcional ao deck
        base_c = int(getattr(s, "tam_fonte_crono", 140))
        base_r = int(getattr(s, "tam_fonte_relogio", 80))
        sz_c = max(18, min(int(h * 0.22), max(base_c // 3, int(h * 0.14))))
        sz_r = max(14, min(int(h * 0.14), max(base_r // 3, int(h * 0.09))))
        cx, cy = getattr(s, "pos_crono_n", (0.5, 0.50))
        rx, ry = getattr(s, "pos_rel_n", (0.5, 0.58))
        if getattr(s, "overlay_mostrar_cron", False):
            font = QFont("Consolas", sz_c, QFont.Bold)
            p.setFont(font)
            p.setPen(cor)
            # desenha centrado no ponto normalizado
            fm = p.fontMetrics()
            txt = s.obter_tempo_formatado()
            tw = fm.horizontalAdvance(txt)
            p.drawText(int(cx * w - tw / 2), int(cy * h), txt)
        if getattr(s, "overlay_mostrar_rel", False):
            font = QFont("Consolas", sz_r, QFont.Bold)
            p.setFont(font)
            p.setPen(cor)
            fm = p.fontMetrics()
            txt = QTime.currentTime().toString("HH:mm:ss")
            tw = fm.horizontalAdvance(txt)
            p.drawText(int(rx * w - tw / 2), int(ry * h), txt)



class CamTelaoOverlay(QWidget):
    """Janela top-level transparente por cima do TELÃO (VLC HWND fica embaixo)."""

    def __init__(self, studio):
        super().__init__(None)  # sem parent Qt → janela independente
        self.studio = studio
        self._img = None
        self.setWindowTitle("A Media Presenter — Cam Overlay")
        flags = (
            Qt.Window
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
        )
        try:
            flags |= Qt.WindowTransparentForInput
        except Exception:
            pass
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setStyleSheet("background: transparent;")
        self._sync = QTimer(self)
        self._sync.setInterval(100)
        self._sync.timeout.connect(self.sync_to_telao)
        self._sync.start()

    def set_frame(self, img):
        self._img = img
        self.update()

    def sync_to_telao(self):
        """Espelha geometria do OutputWindow (TELÃO)."""
        try:
            ow = getattr(self.studio, "output_window", None)
            if ow is None or not ow.isVisible():
                if self.isVisible():
                    self.hide()
                return
            on1 = getattr(self.studio, "_cam_to_telao", False) and not getattr(self.studio, "_cam_blackout", False)
            on2 = getattr(self.studio, "_cam2_to_telao", False) and not getattr(self.studio, "_cam2_blackout", False)
            if not (on1 or on2):
                if self.isVisible():
                    self.hide()
                return
            g = ow.frameGeometry()
            # usa geometria global da janela do telão
            self.setGeometry(g)
            if not self.isVisible():
                self.show()
            self.raise_()
        except Exception:
            pass

    def paintEvent(self, event):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(), QColor(0, 0, 0, 0))
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.Antialiasing, True)
        s = self.studio
        w, h = max(1, self.width()), max(1, self.height())

        def draw_cam(img, scale, nx, ny, shape, blackout_flag, active_flag):
            if not active_flag or blackout_flag:
                return
            if img is None or img.isNull():
                return
            sc = float(scale or 1.0)
            # área disponível na janela (escala do usuário)
            fit_w = w * sc
            fit_h = h * sc
            cx = float(nx) * w
            cy = float(ny) * h
            paint_shaped_cam(p, img, cx, cy, fit_w, fit_h, shape)

        # Cam 1 — prefere frame já composto/recortado
        img1 = getattr(s, "_cam_compose_img", None)
        if img1 is None or img1.isNull():
            img1 = getattr(s, "_cam_last_frame", None) or self._img
        draw_cam(
            img1,
            getattr(s, "cam_scale", 1.0),
            *getattr(s, "cam_pos_n", (0.5, 0.5)),
            getattr(s, "cam_shape", "full") or "full",
            getattr(s, "_cam_blackout", False),
            getattr(s, "_cam_to_telao", False),
        )
        # Cam 2
        draw_cam(
            getattr(s, "_cam2_last_frame", None),
            getattr(s, "cam2_scale", 1.0),
            *getattr(s, "cam2_pos_n", (0.75, 0.75)),
            getattr(s, "cam2_shape", "full") or "full",
            getattr(s, "_cam2_blackout", False),
            getattr(s, "_cam2_to_telao", False),
        )

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            try:
                self.studio.btn_cam_to_telao.setChecked(False)
            except Exception:
                self.hide()
        else:
            super().keyPressEvent(e)


# ============================================================
# POPOUT FULLSCREEN INDEPENDENTE (PVW / PGM)
# ============================================================

class DeckPopoutWindow(QWidget):
    """Janela fullscreen isolada por deck — não compartilha estado com TELÃO,
    cronômetro nem câmera. ESC fecha só esta janela."""

    def __init__(self, studio, role="pvw"):
        super().__init__(None)
        self.studio = studio
        self.role = role  # "pvw" | "pgm"
        title = "PVW" if role == "pvw" else "PGM"
        self.setWindowTitle(f"A Media Presenter — {title} Fullscreen")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setStyleSheet("background:#000;")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.video = VideoSurface(self)
        self.still = QLabel(self)
        self.still.setAlignment(Qt.AlignCenter)
        self.still.setStyleSheet("background:#000;")
        self.still.setScaledContents(False)
        self.still.hide()
        lay.addWidget(self.video)
        lay.addWidget(self.still)
        self._mode = "video"

    def show_on_monitor(self, idx=0):
        screens = QGuiApplication.screens()
        if not screens:
            self.showFullScreen()
            return
        idx = max(0, min(int(idx), len(screens) - 1))
        geo = screens[idx].geometry()
        try:
            self.setScreen(screens[idx])
        except Exception:
            pass
        self.setGeometry(geo)
        self.showFullScreen()
        self.raise_()

    def show_video_surface(self):
        self._mode = "video"
        self.still.hide()
        self.video.show()
        self.video.raise_()

    def show_still(self, pixmap):
        self._mode = "still"
        self.video.hide()
        self.still.show()
        self.still.raise_()
        if pixmap is not None and not pixmap.isNull():
            self.still.setPixmap(
                pixmap.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._mode == "still":
            pm = self.still.pixmap()
            if pm is not None and not pm.isNull():
                # re-scale from original if we stored it
                pass

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(e)

    def mouseDoubleClickEvent(self, e):
        self.close()
        super().mouseDoubleClickEvent(e)

    def closeEvent(self, event):
        try:
            if self.studio is not None:
                self.studio._on_deck_popout_closed(self.role)
        except Exception:
            pass
        event.accept()


# ============================================================
# PLAYLIST COM ARRASTE + DESTAQUE ROXO
# ============================================================

class PlaylistWidget(QListWidget):
    """Reorder por arraste; alvo do encaixe em lilás/roxo."""

    HOVER_BG = QColor("#9B59B6")      # lilás
    HOVER_BG2 = QColor("#B794F4")     # lilás claro
    HOVER_FG = QColor("#FFFFFF")
    NORMAL_FG = QColor("#E8EBF0")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragDropMode(QListWidget.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragEnabled(True)
        self._hover_row = -1
        # evita stylesheet global apagar o lilás do item
        self.setStyleSheet(
            "QListWidget::item:selected{background:#3A2A5A;color:#FFF;}"
            "QListWidget::item:hover{background:#4A3560;}"
        )

    def _pos(self, event):
        try:
            if hasattr(event, "position"):
                return event.position().toPoint()
        except Exception:
            pass
        try:
            return event.pos()
        except Exception:
            return None

    def _clear_hover(self):
        if self._hover_row >= 0:
            item = self.item(self._hover_row)
            if item is not None:
                item.setBackground(QBrush(QColor(0, 0, 0, 0)))
                item.setForeground(QBrush(self.NORMAL_FG))
                try:
                    item.setData(Qt.BackgroundRole, None)
                except Exception:
                    pass
        self._hover_row = -1

    def _paint_hover(self, row):
        if row < 0:
            return
        item = self.item(row)
        if item is None:
            return
        item.setBackground(QBrush(self.HOVER_BG))
        item.setForeground(QBrush(self.HOVER_FG))
        # força papel sem stylesheet apagar
        try:
            item.setData(Qt.BackgroundRole, self.HOVER_BG)
            item.setData(Qt.ForegroundRole, self.HOVER_FG)
        except Exception:
            pass
        self._hover_row = row
        try:
            self.setAutoFillBackground(True)
        except Exception:
            pass
        self.viewport().update()

    def dragEnterEvent(self, event):
        md = event.mimeData()
        if md.hasUrls() or md.hasText() or md.hasFormat("application/x-amp-input-path"):
            event.acceptProposedAction()
            return
        event.acceptProposedAction()
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        super().dragMoveEvent(event)
        event.acceptProposedAction()
        pt = self._pos(event)
        if pt is None:
            return
        idx = self.indexAt(pt)
        row = idx.row() if idx.isValid() else -1
        if row == self._hover_row:
            return
        self._clear_hover()
        if row >= 0:
            self._paint_hover(row)

    def dropEvent(self, event):
        self._clear_hover()
        md = event.mimeData()
        paths = []
        seen = set()

        def _add(fp):
            fp = str(fp or "").strip()
            if not fp or not os.path.isfile(fp):
                return
            key = os.path.normcase(os.path.abspath(fp))
            if key in seen:
                return
            seen.add(key)
            paths.append(fp)

        try:
            if md.hasFormat("application/x-amp-input-path"):
                raw = bytes(md.data("application/x-amp-input-path")).decode("utf-8", errors="ignore")
                for line in raw.split("\n"):
                    _add(line)
        except Exception as e:
            print("[PlaylistWidget.dropEvent]", e)
        try:
            if not paths and md.hasUrls():
                for u in md.urls():
                    _add(u.toLocalFile())
        except Exception as e:
            print("[PlaylistWidget.dropEvent]", e)
        try:
            if not paths and md.hasText():
                for line in str(md.text()).splitlines():
                    _add(line)
        except Exception as e:
            print("[PlaylistWidget.dropEvent]", e)

        if paths:
            try:
                pt = event.position().toPoint() if hasattr(event, "position") else event.pos()
            except Exception:
                pt = event.pos() if hasattr(event, "pos") else None
            row = self.count()
            try:
                if pt is not None:
                    idx = self.indexAt(pt)
                    row = idx.row() if idx.isValid() else self.count()
            except Exception:
                row = self.count()
            w = self.parent()
            while w is not None and not hasattr(w, "_insert_playlist_path"):
                try:
                    w = w.parent()
                except Exception:
                    w = None
            for i, fp in enumerate(paths):
                try:
                    if w is not None and hasattr(w, "_insert_playlist_path"):
                        w._insert_playlist_path(fp, row + i)
                    elif w is not None and hasattr(w, "_add_playlist_item"):
                        w._add_playlist_item(fp, heavy=False)
                except Exception as e:
                    print("[playlist drop input]", e)
            event.acceptProposedAction()
            self.viewport().update()
            return
        super().dropEvent(event)
        self.viewport().update()


    def dragLeaveEvent(self, event):
        self._clear_hover()
        super().dragLeaveEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        # faixa lilás extra no alvo do drop (bem visível)
        if self._hover_row >= 0:
            try:
                idx = self.model().index(self._hover_row, 0)
                rect = self.visualRect(idx)
                if rect.isValid():
                    p = QPainter(self.viewport())
                    p.setPen(QColor("#D4A5FF"))
                    p.setBrush(QColor(155, 89, 182, 90))
                    p.drawRect(rect.adjusted(1, 1, -1, -1))
                    p.end()
            except Exception:
                pass


# ============================================================
# SUPERFÍCIE DE VÍDEO
# ============================================================

class VideoSurface(QFrame):
    doubleClicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_NativeWindow, True)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.setMinimumSize(320, 180)
        self.setStyleSheet("background:#000;")

    def mouseDoubleClickEvent(self, e):
        self.doubleClicked.emit()
        super().mouseDoubleClickEvent(e)


class AspectRatioBox(QWidget):
    """Área 16:9 com duas camadas: vídeo (VLC) e estático (foto/PDF/slide).
    Só uma camada visível por vez — motores não se misturam.
    """

    def __init__(self, video_surface, aspect=16 / 9, parent=None):
        super().__init__(parent)
        # aspect > 0 → força proporção (ex.: 16/9 nos monitores PVW/PGM)
        # aspect <= 0 → preenche 100% (TELÃO / saída vMix)
        self._aspect = float(aspect) if aspect else 0.0
        self._still_mode = "fit"  # fit | stretch  (fotos/PDF no telão)
        self.video = video_surface
        self.video.setParent(self)
        self.still = QLabel(self)
        self.still.setAlignment(Qt.AlignCenter)
        self.still.setStyleSheet("background:#000;")
        self.still.setScaledContents(False)
        self.still.hide()
        # Capa preta durante o arraste — esconde o mosaico do HWND VLC
        self._cover = QWidget(self)
        self._cover.setStyleSheet("background:#000;")
        self._cover.hide()
        self._mode = "video"  # video | still
        self._pixmap = None
        self._on_resized = None
        # v3.0.0 compositor: widget GL permanente sobre o quadro e
        # aviso quando o still muda (p/ virar textura do compositor).
        self._gl_child = None
        self.on_still_changed = None
        # gl_mode: quem desenha é o compositor; vídeo/still ficam
        # ocultos (a superfície de vídeo é janela nativa e pintaria
        # por cima do widget GL se ficasse visível).
        self.gl_mode = False
        self._pending_video_geom = None
        self._applied_video_geom = None
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.timeout.connect(self._commit_video_geometry)
        self.setMinimumSize(160, 90)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setStyleSheet("background:#000;")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._layout_child(defer_video=True)

    def showEvent(self, event):
        super().showEvent(event)
        self._layout_child(defer_video=False)

    def _show_cover(self):
        if self._mode != "video":
            return
        try:
            self._cover.setGeometry(0, 0, max(1, self.width()), max(1, self.height()))
            self._cover.show()
            self._cover.raise_()
        except Exception:
            pass

    def _hide_cover(self):
        try:
            self._cover.hide()
        except Exception:
            pass

    def _commit_video_geometry(self):
        """Aplica geometria final do vídeo; rebind só se o tamanho mudou de verdade."""
        geom = self._pending_video_geom
        if geom is None:
            geom = self._frame_geom()
        x, y, cw, ch = geom
        prev = getattr(self, "_applied_video_geom", None)
        size_changed = True
        if prev is not None:
            size_changed = abs(prev[2] - cw) > 8 or abs(prev[3] - ch) > 8
        try:
            self.video.setGeometry(x, y, cw, ch)
            self._applied_video_geom = (x, y, cw, ch)
        except Exception:
            pass
        self._hide_cover()
        # rebind apenas em mudança real de tamanho (não a cada pixel de arraste)
        if size_changed and callable(self._on_resized):
            try:
                self._on_resized()
            except Exception:
                pass

    def set_still_mode(self, mode):
        self._still_mode = "stretch" if mode == "stretch" else "fit"
        self._layout_child(defer_video=False)

    def _frame_geom(self):
        w = max(1, self.width())
        h = max(1, self.height())
        if self._aspect <= 0:
            return 0, 0, w, h
        target_h = int(w / self._aspect)
        if target_h <= h:
            cw, ch = w, target_h
        else:
            ch = h
            cw = int(h * self._aspect)
        x = (w - cw) // 2
        y = (h - ch) // 2
        return x, y, cw, ch

    def _layout_child(self, defer_video=True):
        """Sempre aplica geometria EXATA (nunca max old/new → evita fantasmas no resize)."""
        x, y, cw, ch = self._frame_geom()
        cw, ch = max(1, int(cw)), max(1, int(ch))
        self._pending_video_geom = (x, y, cw, ch)
        try:
            self.still.setGeometry(x, y, cw, ch)
        except Exception:
            pass
        # Compositor: o widget GL ocupa exatamente o quadro 16:9
        # (ou 100% no telão) e fica acima de vídeo/still.
        if self._gl_child is not None:
            try:
                self._gl_child.setGeometry(x, y, cw, ch)
                if self._gl_child.isVisible():
                    self._gl_child.raise_()
            except Exception:
                pass
        self._hide_cover()
        if self._mode == "still" and self._pixmap is not None and not self._pixmap.isNull():
            if self._still_mode == "stretch":
                self.still.setPixmap(
                    self._pixmap.scaled(cw, ch, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                )
            else:
                self.still.setPixmap(
                    self._pixmap.scaled(cw, ch, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
            self._applied_video_geom = (x, y, cw, ch)
            return
        # Vídeo: geometria sempre atual (MPV acompanha o HWND sem recriar)
        try:
            self.video.setGeometry(x, y, cw, ch)
            self.video.update()
        except Exception:
            pass
        self._applied_video_geom = (x, y, cw, ch)
        # commit só para callbacks opcionais (sem rebind forçado)
        if defer_video:
            self._resize_timer.start(120)
        else:
            self._commit_video_geometry()

    def _notify_still(self):
        cb = getattr(self, "on_still_changed", None)
        if callable(cb):
            try:
                cb(self._pixmap if self._mode == "still" else None)
            except Exception as e:
                print("[aspect still cb]", e)

    def show_video(self):
        self._mode = "video"
        self.still.hide()
        if self.gl_mode:
            self.video.hide()
        else:
            self.video.show()
            self.video.raise_()
        if self._gl_child is not None and self._gl_child.isVisible():
            self._gl_child.raise_()
        self._layout_child(defer_video=False)
        self._notify_still()

    def force_blank(self):
        """Quadro preto imediato (limpar deck). Antes era chamado em
        4 lugares mas não existia — AttributeError engolido pelo
        try/except e o deck dependia do fallback de still preto."""
        pix = QPixmap(16, 9)
        pix.fill(QColor(0, 0, 0))
        self.show_still(pix)

    def show_still(self, pixmap):
        if pixmap is None or pixmap.isNull():
            pixmap = QPixmap(16, 9)
            pixmap.fill(QColor(0, 0, 0))
        self._mode = "still"
        self._pixmap = pixmap
        self.video.hide()
        if self.gl_mode:
            self.still.hide()
        else:
            self.still.show()
            self.still.raise_()
        if self._gl_child is not None and self._gl_child.isVisible():
            self._gl_child.raise_()
        self._layout_child(defer_video=False)
        self._notify_still()

    def clear_still(self):
        self._pixmap = None
        self.still.clear()
        self.show_video()

# ============================================================
# MEDIDOR DE ÁUDIO
# ============================================================

class AudioLevelMeter(QWidget):
    """VU horizontal original — trilha sempre repintada."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(14)
        self.setMinimumWidth(90)
        self.level = self.target = 0.0
        self._tick = QTimer(self)
        self._tick.setInterval(33)
        self._tick.timeout.connect(self.update)
        self._tick.start()

    def set_level(self, v):
        self.target = max(0.0, min(1.0, float(v)))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = max(1, self.width()), max(1, self.height())
        p.fillRect(0, 0, w, h, QColor(30, 34, 40))
        self.level += (self.target - self.level) * (0.38 if self.level < self.target else 0.14)
        if self.level < 0.008:
            self.level = 0.0
        filled = int(w * self.level)
        if filled > 0:
            g = QLinearGradient(0, 0, w, 0)
            g.setColorAt(0.0, QColor(30, 170, 70))
            g.setColorAt(0.55, QColor(210, 180, 40))
            g.setColorAt(0.8, QColor(220, 90, 30))
            g.setColorAt(1.0, QColor(190, 25, 25))
            p.fillRect(0, 1, filled, h - 2, g)


class StereoVU(QWidget):
    """VU estéreo moderno (barras verticais L/R)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(28)
        self.setMinimumHeight(80)
        self.l = self.r = 0.0
        self.tl = self.tr = 0.0
        self._peak_l = self._peak_r = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _tick(self):
        if self.isVisible():
            self.update()

    def set_levels(self, left, right):
        self.tl = max(0.0, min(1.0, float(left)))
        self.tr = max(0.0, min(1.0, float(right)))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = max(1, self.width()), max(1, self.height())
        p.fillRect(0, 0, w, h, QColor(12, 14, 18))
        self.l += (self.tl - self.l) * (0.4 if self.tl > self.l else 0.12)
        self.r += (self.tr - self.r) * (0.4 if self.tr > self.r else 0.12)
        self._peak_l = max(self.l, self._peak_l - 0.008)
        self._peak_r = max(self.r, self._peak_r - 0.008)
        gap, bw = 3, max(1, (w - 9) // 2)

        def bar(x, val, peak):
            bh = max(0, int((h - 6) * val))
            y0 = h - 3 - bh
            g = QLinearGradient(0, h, 0, 0)
            g.setColorAt(0.0, QColor(20, 180, 70))
            g.setColorAt(0.55, QColor(210, 180, 40))
            g.setColorAt(0.82, QColor(220, 90, 30))
            g.setColorAt(1.0, QColor(200, 30, 30))
            p.fillRect(x, y0, bw, bh, g)
            py = h - 3 - int((h - 6) * peak)
            p.fillRect(x, py, bw, 2, QColor(255, 255, 255, 180))

        bar(3, self.l, self._peak_l)
        bar(3 + bw + gap, self.r, self._peak_r)


class VerticalAudioMeter(QWidget):
    """VU vertical fino (estilo vMix) — painel do moderador."""

    def __init__(self, parent=None, channel=""):
        super().__init__(parent)
        self.setFixedWidth(8)
        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        self.level = self.target = 0.0
        self._tick = QTimer(self)
        self._tick.setInterval(33)
        self._tick.timeout.connect(self.update)
        self._tick.start()

    def set_level(self, v):
        self.target = max(0.0, min(1.0, float(v)))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = max(1, self.width()), max(1, self.height())
        p.fillRect(0, 0, w, h, QColor(22, 26, 32))
        self.level += (self.target - self.level) * (0.40 if self.level < self.target else 0.16)
        if self.level < 0.008:
            self.level = 0.0
        filled = int(h * self.level)
        if filled > 0:
            g = QLinearGradient(0, h, 0, 0)
            g.setColorAt(0.0, QColor(30, 170, 70))
            g.setColorAt(0.55, QColor(40, 200, 80))
            g.setColorAt(0.78, QColor(210, 180, 40))
            g.setColorAt(0.92, QColor(220, 90, 30))
            g.setColorAt(1.0, QColor(190, 25, 25))
            p.fillRect(1, h - filled, w - 2, filled, g)


class CamPreviewWidget(QWidget):
    """Preview da captura: quadro 16:9, arraste e zoom. role='cam'|'cam2'."""

    def __init__(self, studio, parent=None, role="cam"):
        super().__init__(parent)
        self.studio = studio
        self.role = role  # "cam" | "cam2"
        self.setMinimumSize(200, 120)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setStyleSheet("background:#12161C; border:1px solid #2A4050; border-radius:6px;")
        self.setCursor(Qt.SizeAllCursor)
        self.setToolTip("Arraste para posicionar · Scroll para zoom")
        self._drag = None
        self._frame_img = None

    def set_frame(self, img):
        self._frame_img = img
        self.update()

    def _frame_geom(self):
        """Quadro 16:9 centrado — mesma lógica do preview do cronômetro (posição 1:1 na projeção)."""
        W, H = max(1, self.width()), max(1, self.height())
        ar = 16 / 9
        if W / H > ar:
            fh = max(1, H - 16)
            fw = int(fh * ar)
        else:
            fw = max(1, W - 16)
            fh = int(fw / ar)
        return (W - fw) // 2, (H - fh) // 2, fw, fh

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#12161C"))
        fx, fy, fw, fh = self._frame_geom()
        bg = getattr(s, "_cam_bg_color", None) if (s := self.studio) else None
        fill_c = bg if isinstance(bg, QColor) and bg.isValid() else QColor("#05080C")
        p.fillRect(fx, fy, fw, fh, fill_c)
        p.setPen(QColor("#3A5568"))
        p.drawRect(fx, fy, fw - 1, fh - 1)
        # cruz de centro (como cronômetro)
        p.setPen(QColor("#2A3848"))
        p.drawLine(fx + fw // 2, fy, fx + fw // 2, fy + fh)
        p.drawLine(fx, fy + fh // 2, fx + fw, fy + fh // 2)
        s = self.studio
        if self.role == "cam2":
            img = self._frame_img
            scale = float(getattr(s, "cam2_scale", 1.0) or 1.0)
            nx, ny = getattr(s, "cam2_pos_n", (0.75, 0.75))
            shape = getattr(s, "cam2_shape", "full") or "full"
        else:
            comp = getattr(s, "_cam_compose_img", None)
            img = comp if (comp is not None and not comp.isNull()) else self._frame_img
            scale = float(getattr(s, "cam_scale", 1.0) or 1.0)
            nx, ny = getattr(s, "cam_pos_n", (0.5, 0.5))
            shape = getattr(s, "cam_shape", "full") or "full"
        if img is not None and not img.isNull():
            iw, ih = img.width(), img.height()
            if iw > 0 and ih > 0:
                # área do quadro 16:9 × escala do usuário
                fit_w = fw * scale
                fit_h = fh * scale
                cx = fx + nx * fw
                cy = fy + ny * fh
                paint_shaped_cam(p, img, cx, cy, fit_w, fit_h, shape)
                if shape == "circle":
                    # contorno guia no preview
                    side = min(fit_w, fit_h)
                    # recompute side from actual image aspect
                    cropped = apply_cam_shape_to_image(img, "circle")
                    if cropped is not None and not cropped.isNull():
                        sc2 = min(fit_w / cropped.width(), fit_h / cropped.height())
                        side = max(1, int(min(cropped.width(), cropped.height()) * sc2))
                    p.setPen(QColor("#00FFCC"))
                    p.drawEllipse(int(cx - side / 2), int(cy - side / 2), side, side)
        p.setPen(QColor("#5A6570"))
        p.setFont(QFont("Segoe UI", 8))
        p.drawText(fx + 6, fy + fh - 6, "16:9 · posição = projeção · arraste · scroll")

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        pos = event.position() if hasattr(event, "position") else event.pos()
        fx, fy, fw, fh = self._frame_geom()
        if self.role == "cam2":
            pos0 = getattr(self.studio, "cam2_pos_n", (0.75, 0.75))
        else:
            pos0 = getattr(self.studio, "cam_pos_n", (0.5, 0.5))
        self._drag = (float(pos.x()) - fx, float(pos.y()) - fy, pos0)
        event.accept()

    def mouseMoveEvent(self, event):
        if self._drag is None:
            return
        ox, oy, (nx0, ny0) = self._drag
        pos = event.position() if hasattr(event, "position") else event.pos()
        fx, fy, fw, fh = self._frame_geom()
        if fw < 1 or fh < 1:
            return
        dx = (float(pos.x()) - fx - ox) / fw
        dy = (float(pos.y()) - fy - oy) / fh
        if self.role == "cam2":
            self.studio.cam2_pos_n = (max(0.0, min(1.0, nx0 + dx)), max(0.0, min(1.0, ny0 + dy)))
        else:
            self.studio.cam_pos_n = (max(0.0, min(1.0, nx0 + dx)), max(0.0, min(1.0, ny0 + dy)))
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event):
        self._drag = None
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        s = self.studio
        delta = 0.05 if event.angleDelta().y() > 0 else -0.05
        if self.role == "cam2":
            s.cam2_scale = max(0.2, min(4.0, float(getattr(s, "cam2_scale", 1.0)) + delta))
        else:
            s.cam_scale = max(0.2, min(4.0, float(getattr(s, "cam_scale", 1.0)) + delta))
        self.update()
        event.accept()


class CamOutputWindow(QWidget):
    """Cena composta (estilo OBS/vMix): Cam1 + Cam2 na mesma tela, sem se substituírem."""

    def __init__(self, studio, monitor_idx=0):
        super().__init__(None)
        self.studio = studio
        self.monitor_idx = int(monitor_idx)
        self.setWindowTitle("A Media Presenter — Cena Captura")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setStyleSheet("background:#000;")
        self._timer = QTimer(self)
        self._timer.setInterval(50)  # ~20 fps
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _tick(self):
        s = self.studio
        if not self.isVisible():
            return
        # só redesenha se houve frame novo ou dirty
        if getattr(s, "_cam_scene_dirty", False) or getattr(s, "_cam2_dirty", False):
            self.update()

    def set_frame(self, img):
        # mantido por compatibilidade — a cena lê frames do studio
        self.update()

    def move_to_monitor(self, idx):
        screens = QGuiApplication.screens()
        if not screens:
            return
        idx = max(0, min(int(idx), len(screens) - 1))
        self.monitor_idx = idx
        self.setGeometry(screens[idx].geometry())
        self.showFullScreen()
        self.raise_()
        self.activateWindow()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.fillRect(self.rect(), QColor(0, 0, 0))
        s = self.studio
        try:
            bg = getattr(s, "_cam_bg_color", None)
            if isinstance(bg, QColor) and bg.isValid():
                p.fillRect(self.rect(), bg)
        except Exception:
            pass
        w, h = max(1, self.width()), max(1, self.height())

        def draw_layer(img, scale, nx, ny, shape, muted_blackout):
            if muted_blackout:
                return
            if img is None or img.isNull():
                return
            sc = float(scale or 1.0)
            fit_w = w * sc
            fit_h = h * sc
            cx = float(nx) * w
            cy = float(ny) * h
            paint_shaped_cam(p, img, cx, cy, fit_w, fit_h, shape)

        # Cam 1 — usa frame composto (já com recorte de formato)
        if getattr(s, "_cam_proj_active", False) or getattr(s, "_cam_to_telao", False):
            img1 = getattr(s, "_cam_compose_img", None)
            if img1 is None or img1.isNull():
                img1 = getattr(s, "_cam_last_frame", None)
            draw_layer(
                img1,
                getattr(s, "cam_scale", 1.0),
                *getattr(s, "cam_pos_n", (0.5, 0.5)),
                getattr(s, "cam_shape", "full") or "full",
                getattr(s, "_cam_blackout", False),
            )
        # Cam 2
        if getattr(s, "_cam2_proj_active", False):
            draw_layer(
                getattr(s, "_cam2_last_frame", None),
                getattr(s, "cam2_scale", 1.0),
                *getattr(s, "cam2_pos_n", (0.75, 0.75)),
                getattr(s, "cam2_shape", "full") or "full",
                getattr(s, "_cam2_blackout", False),
            )

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            try:
                self.studio.fechar_todas_saidas_cam()
            except Exception:
                self.hide()
        else:
            super().keyPressEvent(e)


# ============================================================
# DECK VLC
# ============================================================

class MPVDeck:
    """Motor MPV dedicado a um deck (PVW / PGM / TELÃO).

    API compatível com o antigo VLCDeck:
      load, load_mrl, play, pause, stop, time, length, set_time,
      set_volume, set_muted, set_rate, set_aspect, is_playing, ended,
      show_first_frame, set_surface, _bind, release
    """

    def __init__(self, surface, name, muted=False, no_audio=False, low_latency=False,
                 render_api=False):
        self.surface = surface
        self.name = name
        self.no_audio = bool(no_audio)
        self.low_latency = bool(low_latency)
        # v3.0.0: deck do compositor permanente — vo=libmpv, sem
        # janela nativa; quem desenha é o CompositorWidget via
        # MpvRenderContext. O resto da API é idêntico.
        self.render_api = bool(render_api)
        self._volume = 100.0
        self._output_volume = None   # volume real mandado ao mpv
        self._last_seek_mono = 0.0   # p/ diagnóstico (seek perto do TAKE)
        self._user_muted = bool(muted)
        self._released = False
        self._load_gen = 0
        self._last_bind_size = None
        self._last_wid = None
        self.media_path = None
        self.player = None
        self._last_time_ms = 0
        self._last_len_ms = 0
        if not self.render_api:
            try:
                if self.surface is not None:
                    self.surface.setAttribute(Qt.WA_NativeWindow, True)
                    _ = self.surface.winId()
            except Exception:
                pass
        self._create_player(force_wid=not self.render_api)
        self._apply_audio_state()

    def _ok(self):
        return (not self._released) and (self.player is not None)

    def _create_player(self, force_wid=False):
        wid = 0
        try:
            if self.surface is not None:
                wid = int(self.surface.winId())
        except Exception:
            wid = 0
        if force_wid and wid == 0 and self.surface is not None:
            try:
                self.surface.setAttribute(Qt.WA_NativeWindow, True)
                self.surface.show()
                wid = int(self.surface.winId())
            except Exception:
                wid = 0
        try:
            if self.player is not None:
                try:
                    self.player.terminate()
                except Exception:
                    pass
                self.player = None
        except Exception:
            pass
        try:
            extra = None
            if getattr(self, "render_api", False):
                # Compositor: o embedder (nós) apresenta os quadros.
                # hwdec explícito e cache mais leve p/ GPU integrada:
                # auto-safe escolhe d3d11va (direto ou copy) conforme o
                # interop GL; demuxer menor evita 2 buffers gigantes
                # competindo por RAM/banda com a iGPU.
                extra = {
                    "vo": "libmpv",
                    "hwdec": "auto-safe",
                    "gpu_hwdec_interop": "auto",
                    "vd_lavc_threads": "0",
                    "demuxer_max_bytes": "64M",
                    "demuxer_max_back_bytes": "16M",
                    "demuxer_readahead_secs": "3.0",
                    "cache_secs": "6",
                }
                wid = 0
            self.player = create_mpv_player(wid=wid if wid else None, no_audio=self.no_audio, extra=extra, low_latency=getattr(self, 'low_latency', False))
            self._last_wid = wid if wid else None
            if self.surface is not None:
                w = max(1, int(self.surface.width()))
                h = max(1, int(self.surface.height()))
                self._last_bind_size = (w, h)
        except Exception as e:
            print(f"[MPV:{self.name}] create:", e)
            self.player = None

    def _apply_audio_state(self):
        # v3.2.0: silêncio é VOLUME 0, nunca mute=True. O mute do mpv
        # pode desligar/reabrir a cadeia de saída (WASAPI); desmutar
        # no clique do TAKE custava dezenas/centenas de ms e travava
        # o início do fade. Com volume 0 a cadeia fica quente e a
        # rampa do crossfade é só volume, como no OBS.
        if not self._ok() or self.no_audio:
            return
        try:
            self.player.mute = False
            vol = 0.0 if self._user_muted else float(self._volume)
            self.player.volume = vol
            self._output_volume = vol
        except Exception as e:
            print("[deck volume]", e)

    def set_output_volume(self, v):
        """Volume real de saída (rampa do fader), sem mexer no mute
        do operador nem no volume configurado do deck."""
        vol = max(0.0, min(100.0, float(v)))
        self._output_volume = vol
        if self.no_audio or not self._ok():
            return
        try:
            self.player.mute = False
            self.player.volume = vol
        except Exception as e:
            print("[deck volume]", e)

    def enable_vu_meter(self):
        """Garante filtro de medição (astats) no pipeline de áudio."""
        if not self._ok() or self.no_audio:
            return False
        pl = self.player
        filters = (
            "lavfi=[astats=metadata=1:reset=1:length=0.05]",
            "lavfi=[astats=metadata=1:reset=1]",
            "lavfi=[ebur128=metadata=1]",
        )
        ok = False
        for filt in filters:
            try:
                try:
                    pl.command("af", "set", filt)
                except Exception:
                    try:
                        pl.command("af", "add", filt)
                    except Exception:
                        pl.af = filt
                ok = True
                break
            except Exception:
                continue
        self._vu_meter_on = bool(ok)
        if not ok:
            print(f"[vu af {self.name}] não anexou medidor")
        # cache de nível via observe (quando libmpv expõe)
        if not getattr(self, "_vu_obs", False):
            self._vu_cache = 0.0
            try:
                import math as _math

                def _on_af_meta(_name, value):
                    try:
                        if not value:
                            return
                        items = value.items() if isinstance(value, dict) else []
                        best = None
                        for k, v in items:
                            ks = str(k).lower()
                            if "rms" not in ks and "peak" not in ks and "r128" not in ks:
                                continue
                            try:
                                s = str(v).strip().lower()
                                if s in ("-inf", ""):
                                    continue
                                db = float(v)
                                if db != db or db <= -70:
                                    continue
                                lin = _math.pow(10.0, db / 20.0)
                                vu = _math.sqrt(max(0.0, min(1.0, lin * 2.8)))
                                if best is None or vu > best:
                                    best = vu
                            except Exception:
                                pass
                        if best is not None:
                            self._vu_cache = float(best)
                    except Exception:
                        pass

                try:
                    pl.observe_property("af-metadata", _on_af_meta)
                except Exception:
                    try:
                        pl.observe_property("af-metadata", lambda n, v: _on_af_meta(n, v))
                    except Exception:
                        pass
                self._vu_obs = True
            except Exception:
                pass
        return ok

    def read_vu_level(self):
        """Nível 0..1 em tempo real (RMS/Peak). 0.0=silêncio; None=sem medidor."""
        if not self._ok() or self.no_audio:
            return None
        if self._user_muted:
            return 0.0
        try:
            if bool(self.player.pause):
                return 0.0
        except Exception:
            pass
        pl = self.player
        import math

        def db_to_vu(db):
            try:
                if db is None:
                    return None
                s = str(db).strip().lower()
                if s in ("-inf", "inf", "nan", ""):
                    return 0.0 if s == "-inf" else None
                db = float(db)
            except Exception:
                return None
            if db != db:  # NaN
                return None
            if db <= -70.0:
                return 0.0
            lin = math.pow(10.0, db / 20.0)
            vu = math.sqrt(max(0.0, min(1.0, lin * 2.8)))
            return max(0.0, min(1.0, vu))

        meta = None
        for getter in (
            lambda: pl._get_property("af-metadata"),
            lambda: pl["af-metadata"],
            lambda: getattr(pl, "af_metadata", None),
            lambda: pl.command_raw({"request_type": "get_property", "name": "af-metadata"}),
        ):
            try:
                meta = getter()
                if isinstance(meta, dict) and meta:
                    break
                if meta:
                    break
            except Exception:
                meta = None
        # tenta chaves diretas do astats
        if not meta:
            direct_keys = (
                "af-metadata/lavfi.astats.Overall.RMS_level",
                "af-metadata/lavfi.astats.1.RMS_level",
                "af-metadata/lavfi.astats.Overall.Peak_level",
                "af-metadata/lavfi.astats.1.Peak_level",
            )
            for dk in direct_keys:
                try:
                    v = pl._get_property(dk)
                    if v is not None:
                        meta = {dk: v}
                        break
                except Exception:
                    try:
                        v = pl[dk]
                        if v is not None:
                            meta = {dk: v}
                            break
                    except Exception:
                        pass
        if isinstance(meta, dict) and meta:
            keys = list(meta.keys())
            ordered = (
                [k for k in keys if "rms_level" in str(k).lower()]
                + [k for k in keys if "rms" in str(k).lower()]
                + [k for k in keys if "r128" in str(k).lower()]
                + [k for k in keys if "peak_level" in str(k).lower()]
                + [k for k in keys if "peak" in str(k).lower()]
                + keys
            )
            seen = set()
            for key in ordered:
                if key in seen:
                    continue
                seen.add(key)
                try:
                    v = db_to_vu(meta[key])
                except Exception:
                    v = None
                if v is not None:
                    return v

        for prop in ("audio-out-peak", "ao-peak", "audio-out-rms"):
            raw = None
            try:
                raw = pl._get_property(prop)
            except Exception:
                try:
                    raw = pl[prop]
                except Exception:
                    raw = None
            if raw is None:
                continue
            try:
                if isinstance(raw, (list, tuple)):
                    nums = []
                    for x in raw:
                        try:
                            if x is None:
                                continue
                            s = str(x).strip().lower()
                            if s in ("-inf", ""):
                                continue
                            nums.append(float(x))
                        except Exception:
                            pass
                    raw = max(nums) if nums else None
                if raw is None:
                    continue
                f = float(raw)
                if f < 0:
                    v = db_to_vu(f)
                else:
                    v = max(0.0, min(1.0, math.sqrt(min(1.0, f))))
                if v is not None:
                    return v
            except Exception:
                pass
                # cache do observe_property
        try:
            c = float(getattr(self, "_vu_cache", 0.0) or 0.0)
            if c > 0.0005:
                return max(0.0, min(1.0, c))
        except Exception:
            pass
        return None
    def set_surface(self, surface, rebind=True):
        if surface is None:
            return
        self.surface = surface
        if getattr(self, "render_api", False):
            return  # compositor: superfície é só referência de layout
        try:
            surface.setAttribute(Qt.WA_NativeWindow, True)
            _ = surface.winId()
        except Exception:
            pass
        self._last_wid = None
        if rebind:
            self._bind(force=True)

    def _bind(self, force=False):
        """Associa o HWND/XID ao MPV. Evita recriar o player sem necessidade."""
        if getattr(self, "render_api", False):
            return  # vo=libmpv: apresentação é do CompositorWidget
        if not self._ok() or self.surface is None:
            return
        try:
            try:
                self.surface.setAttribute(Qt.WA_NativeWindow, True)
            except Exception as e:
                log_rate_limited("MPVDeck._bind", e)
            w = max(1, int(self.surface.width()))
            h = max(1, int(self.surface.height()))
            wid = int(self.surface.winId())
            if wid == 0:
                return
            last = self._last_bind_size
            size_changed = last is None or abs(last[0] - w) > 4 or abs(last[1] - h) > 4
            wid_changed = self._last_wid != wid
            if not force:
                if not size_changed and not wid_changed:
                    return
                if wid_changed and not size_changed:
                    return
            self._last_bind_size = (w, h)
            # Mudança de HWND: recria o player no novo wid (mpv não troca wid em runtime de forma confiável)
            if force or wid_changed or self.player is None:
                path = self.media_path
                was_playing = False
                tpos = 0.0
                try:
                    was_playing = bool(self.is_playing())
                    tpos = float(self.time() or 0) / 1000.0
                except Exception as e:
                    log_rate_limited("MPVDeck._bind", e)
                self._create_player(force_wid=True)
                self._apply_audio_state()
                if path:
                    try:
                        self.player.play(path)
                        if tpos > 0.05:
                            try:
                                self.player.time_pos = tpos
                            except Exception as e:
                                log_rate_limited("MPVDeck._bind", e)
                        if not was_playing:
                            self.pause()
                    except Exception as e:
                        log_rate_limited("MPVDeck._bind", e)
                # reaplicar Fit/Stretch após recriar o player (senão TELÃO volta ao padrão)
                try:
                    am = getattr(self, "_aspect_mode", None)
                    if am:
                        self.set_aspect(
                            am,
                            getattr(self, "_aspect_w", 0) or w,
                            getattr(self, "_aspect_h", 0) or h,
                        )
                except Exception as e:
                    log_rate_limited("MPVDeck._bind", e)
            else:
                self._last_wid = wid
        except Exception as e:
            print(f"[MPV:{self.name}] bind:", e)

    def load(self, path, autoplay=False, start_ms=None):
        """Carrega arquivo de forma estável (um loadfile, pause/play claros)."""
        if not self._ok():
            return False
        if not path or not os.path.isfile(path):
            return False
        self._load_gen += 1
        gen = self._load_gen
        try:
            self._bind(force=False)
            # loadfile replace = troca limpa (menos glitch que play em loop)
            try:
                self.player.command("loadfile", path, "replace")
            except Exception:
                self.player.play(path)
            if gen != self._load_gen:
                return False
            self.media_path = path
            self._last_time_ms = int(start_ms or 0) if start_ms else 0
            self._apply_audio_state()
            try:
                if not self.no_audio:
                    self._vu_meter_on = False
                    self._vu_cache = 0.0
                    self.enable_vu_meter()
            except Exception as e:
                log_rate_limited("MPVDeck.load", e)
            if start_ms is not None and int(start_ms) > 0:
                try:
                    self.player.command("seek", float(start_ms) / 1000.0, "absolute")
                except Exception:
                    try:
                        self.player.time_pos = max(0.0, float(start_ms) / 1000.0)
                    except Exception as e:
                        log_rate_limited("MPVDeck.load", e)
            try:
                self.player.pause = not bool(autoplay)
            except Exception as e:
                log_rate_limited("MPVDeck.load", e)
            try:
                am = getattr(self, "_aspect_mode", None)
                if am:
                    aw = int(getattr(self, "_aspect_w", 0) or 0)
                    ah = int(getattr(self, "_aspect_h", 0) or 0)
                    if (aw < 2 or ah < 2) and self.surface is not None:
                        try:
                            aw = max(aw, int(self.surface.width()) or 0)
                            ah = max(ah, int(self.surface.height()) or 0)
                        except Exception as e:
                            log_rate_limited("MPVDeck.load", e)
                    self.set_aspect(am, aw, ah)
            except Exception as e:
                log_rate_limited("MPVDeck.load", e)
            return True
        except Exception as e:
            print(f"[MPV:{self.name}] load:", e)
            return False

    def load_mrl(self, mrl, options=None, autoplay=False):
        """Carrega MRL (ex.: av://dshow:...). options ignoradas ou convertidas levemente."""
        if not self._ok() or not mrl:
            return False
        self._load_gen += 1
        gen = self._load_gen
        try:
            # opções VLC dshow → mpv avdevice quando possível
            src = str(mrl)
            if options:
                # junta hints no path se for dshow
                vdev = adev = None
                for opt in options:
                    o = str(opt)
                    if o.startswith(":dshow-vdev="):
                        vdev = o.split("=", 1)[-1]
                    elif o.startswith(":dshow-adev="):
                        adev = o.split("=", 1)[-1]
                if src.startswith("dshow://") and vdev:
                    # mpv: av://dshow:video=NAME:audio=NAME
                    if adev is not None and adev != "":
                        src = f"av://dshow:video={vdev}:audio={adev}"
                    else:
                        src = f"av://dshow:video={vdev}"
                elif src.startswith("v4l2://"):
                    src = src  # mpv aceita v4l2://
            self.player.play(src)
            self.media_path = src
            self._apply_audio_state()
            if not autoplay or gen != self._load_gen:
                try:
                    self.player.pause = True
                except Exception as e:
                    log_rate_limited("MPVDeck.load_mrl", e)
            else:
                try:
                    self.player.pause = False
                except Exception as e:
                    log_rate_limited("MPVDeck.load_mrl", e)
            return True
        except Exception as e:
            print(f"[MPV:{self.name}] load_mrl:", e)
            return False

    def play(self):
        if not self._ok():
            return
        try:
            self.player.pause = False
        except Exception as e:
            log_rate_limited("MPVDeck.play", e)

    def pause(self):
        if not self._ok():
            return
        try:
            self.player.pause = True
        except Exception as e:
            log_rate_limited("MPVDeck.pause", e)

    def stop(self):
        if not self._ok():
            return
        try:
            self.player.command("stop")
        except Exception:
            try:
                self.player.pause = True
            except Exception as e:
                log_rate_limited("MPVDeck.stop", e)
        self.media_path = None
        try:
            # força buffer preto no vo
            self.player["background"] = "0.0/0.0/0.0/1.0"
        except Exception as e:
            log_rate_limited("MPVDeck.stop", e)


    def warm_buffer(self, min_secs=2.0, timeout_ms=3000):
        """Pede readahead ao demuxer SEM bloquear e SEM pausar.

        v3.2.0: a versão antiga esperava até 1,8–2,2 s na thread da
        GUI (processEvents + sleep), pausava o deck e chamava
        show_first_frame — matava o PVW vivo logo após o load e o
        TAKE seguinte acordava o decoder com seek+play (demora de
        2–3 s + mistura para textura fria/preta = perda de cor).
        Agora só ajusta as opções e volta já; quem mantém o PVW
        quente é ele tocando vivo (vMix), não uma espera na GUI.
        timeout_ms é aceito por compatibilidade e ignorado.
        """
        if not self._ok():
            return False
        try:
            for key, val in (
                ("demuxer-readahead-secs", float(min_secs) + 1.0),
                ("cache-secs", max(8.0, float(min_secs) * 3)),
            ):
                try:
                    self.player[key] = val
                except Exception:
                    try:
                        self.player.command("set", key, str(val))
                    except Exception:
                        pass
        except Exception:
            pass
        return True

    def show_first_frame(self, at_ms=0):
        """PVW: carrega quadro e fica pausado."""
        if not self._ok():
            return
        try:
            ms = max(0, int(at_ms or 0))
            try:
                self.set_output_volume(0)
            except Exception as e:
                log_rate_limited("MPVDeck.show_first_frame", e)
            try:
                self.player.pause = False
            except Exception as e:
                log_rate_limited("MPVDeck.show_first_frame", e)
            if ms > 0:
                try:
                    self.player.time_pos = ms / 1000.0
                except Exception as e:
                    log_rate_limited("MPVDeck.show_first_frame", e)
            self.pause()
            self._apply_audio_state()
        except Exception as e:
            print(f"[MPV:{self.name}] first_frame:", e)

    def get_volume(self):
        if self.no_audio or not self._ok():
            return 0
        try:
            v = self.player.volume
            return int(v if v is not None else self._volume)
        except Exception:
            return int(self._volume)

    def set_volume(self, v):
        self._volume = max(0, min(100, float(v)))
        if self.no_audio or not self._ok():
            return
        if not self._user_muted:
            self.set_output_volume(self._volume)

    def set_muted(self, muted):
        self._user_muted = bool(muted)
        self._apply_audio_state()

    def set_audio_device(self, device_id):
        """Define dispositivo de saída (WASAPI). device_id None/'auto' = padrão do SO."""
        if not self._ok() or self.no_audio:
            return
        try:
            dev = device_id or "auto"
            self.player["audio-device"] = str(dev)
        except Exception as e:
            print(f"[MPV:{self.name}] audio-device:", e)

    def time(self):
        """Posição em ms (atualiza enquanto o vídeo roda)."""
        if not self._ok():
            return int(getattr(self, "_last_time_ms", 0) or 0)
        t = None
        try:
            t = self.player.time_pos
        except Exception:
            t = None
        if t is None:
            try:
                t = self.player["time-pos"]
            except Exception:
                t = None
        if t is None:
            try:
                t = self.player.playback_time
            except Exception:
                t = None
        if t is None:
            return int(getattr(self, "_last_time_ms", 0) or 0)
        try:
            ms = int(float(t) * 1000)
            if ms >= 0:
                self._last_time_ms = ms
            return max(0, ms)
        except Exception:
            return int(getattr(self, "_last_time_ms", 0) or 0)

    def length(self):
        """Duração em ms (cacheia quando o MPV informa)."""
        if not self._ok():
            return int(getattr(self, "_last_len_ms", 0) or 0)
        d = None
        try:
            d = self.player.duration
        except Exception:
            d = None
        if d is None:
            try:
                d = self.player["duration"]
            except Exception:
                d = None
        if d is None or float(d or 0) <= 0:
            return int(getattr(self, "_last_len_ms", 0) or 0)
        try:
            ms = int(float(d) * 1000)
            if ms > 0:
                self._last_len_ms = ms
            return max(0, ms)
        except Exception:
            return int(getattr(self, "_last_len_ms", 0) or 0)

    def set_time(self, ms, exact=True):
        """Seek absoluto.
        exact=True → frame preciso (timeline do studio).
        exact=False → seek suave (espelho TELÃO: evita micro-freeze).
        """
        if not self._ok():
            return
        self._last_seek_mono = time.monotonic()
        try:
            sec = max(0.0, float(ms) / 1000.0)
            leng = 0.0
            try:
                leng = float(self.length() or 0) / 1000.0
            except Exception:
                leng = 0.0
            if leng > 0.05:
                sec = min(sec, max(0.0, leng - 0.05))
            if exact:
                try:
                    self.player.command("seek", sec, "absolute", "exact")
                except Exception:
                    try:
                        self.player.command("seek", sec, "absolute")
                    except Exception:
                        self.player.time_pos = sec
            else:
                # keyframes / time_pos — bem menos travadinha no espelho
                try:
                    self.player.command("seek", sec, "absolute", "keyframes")
                except Exception:
                    try:
                        self.player.time_pos = sec
                    except Exception:
                        try:
                            self.player.command("seek", sec, "absolute")
                        except Exception as e:
                            log_rate_limited("MPVDeck.set_time", e)
            self._last_time_ms = int(sec * 1000)
            self._seek_guard_until = time.time() + (1.6 if exact else 0.4)
        except Exception as e:
            print(f"[MPV:{self.name}] set_time:", e)

    def is_playing(self):
        if not self._ok():
            return False
        try:
            if bool(self.player.pause):
                return False
            # core-idle True = parado
            try:
                if bool(self.player.core_idle):
                    return False
            except Exception:
                pass
            return bool(self.media_path)
        except Exception:
            return False

    def ended(self):
        if not self._ok():
            return False
        try:
            try:
                eof = self.player.eof_reached
                if eof is not None and bool(eof):
                    return True
            except Exception:
                pass
            try:
                if bool(self.player["eof-reached"]):
                    return True
            except Exception:
                pass
            d = self.length()
            t = self.time()
            if d > 500 and t >= d - 200:
                return True
            # idle no fim
            try:
                if d > 500 and t >= d - 500 and bool(self.player.core_idle):
                    return True
            except Exception:
                pass
            return False
        except Exception:
            return False

    def set_rate(self, r):
        if not self._ok():
            return
        try:
            import math as _math
            rate = float(r)
            if not _math.isfinite(rate):
                rate = 1.0
            rate = max(0.25, min(4.0, rate))
            self.player.speed = rate
        except Exception as e:
            log_rate_limited("MPVDeck.set_rate", e)

    def set_aspect(self, mode, window_w=0, window_h=0):
        """Fit = proporção original; Stretch = preenche o quadro (vídeo MPV).

        Só propriedades de aspect — não mexe em load/play/sync.
        MPV com wid: keepaspect=no estica pixels no HWND; NÃO usar
        video-aspect-override = tamanho da janela (isso anula o stretch visual).
        """
        self._aspect_mode = mode
        self._aspect_w = int(window_w or 0)
        self._aspect_h = int(window_h or 0)
        if not self._ok():
            return
        mode = (mode or "fit").lower().strip()
        if mode in ("original", "nativo", "src"):
            mode = "source"
        if mode in ("preencher", "fill", "cover"):
            mode = "stretch"
        fill = mode in ("stretch",)

        def _set(key, val):
            # python-mpv / libmpv preferem yes|no em várias props booleanas
            if isinstance(val, bool):
                val_yesno = "yes" if val else "no"
            else:
                val_yesno = val
            for attempt in (val, val_yesno):
                try:
                    self.player[key] = attempt
                    return True
                except Exception:
                    pass
                try:
                    self.player.command("set", key, str(attempt))
                    return True
                except Exception:
                    pass
            alt = key.replace("-", "_")
            try:
                setattr(self.player, alt, val)
                return True
            except Exception:
                try:
                    setattr(self.player, alt, val_yesno)
                    return True
                except Exception:
                    return False

        try:
            # baseline limpa (sem zoom/crop)
            _set("video-zoom", 0)
            _set("video-pan-x", 0)
            _set("video-pan-y", 0)
            _set("panscan", 0)
            _set("video-unscaled", "no")
            if fill:
                # STRETCH / Preencher: preenche o HWND distorcendo se preciso
                _set("keepaspect", "no")
                _set("keepaspect-window", "no")
                _set("video-aspect-override", "no")
            elif mode in ("widescreen", "ws", "16:9", "16/9"):
                _set("keepaspect", "yes")
                _set("keepaspect-window", "yes")
                _set("video-aspect-override", "16:9")
            elif mode in ("normal", "4:3", "4/3", "standard"):
                _set("keepaspect", "yes")
                _set("keepaspect-window", "yes")
                _set("video-aspect-override", "4:3")
            elif mode in ("anamorphic", "ana", "anamorphic16"):
                # anamorphic → exibir como 16:9
                _set("keepaspect", "yes")
                _set("keepaspect-window", "yes")
                _set("video-aspect-override", "16:9")
            else:
                # source / fit / original: proporção nativa do arquivo
                _set("keepaspect", "yes")
                _set("keepaspect-window", "yes")
                _set("video-aspect-override", "no")
                _set("panscan", 0)
        except Exception as e:
            print(f"[MPV:{self.name}] set_aspect:", e)


    def seek_relative(self, sec):
        cur = self.time()
        leng = self.length()
        t = cur + int(sec * 1000)
        if leng > 0:
            t = max(0, min(t, leng - 50))
        self.set_time(t)

    def release(self):
        self._released = True
        self._load_gen += 1
        try:
            if self.player is not None:
                try:
                    self.player.command("stop")
                except Exception:
                    pass
                try:
                    self.player.terminate()
                except Exception:
                    pass
        except Exception:
            pass
        self.player = None
        self.media_path = None


# ============================================================
# TELÃO
# ============================================================

class OutputWindow(QMainWindow):
    """TELÃO: tela cheia exclusiva no monitor escolhido (sem barra do Windows).
    O quadro preenche 100% da tela; proporção Fit/Stretch fica a cargo do VLC
    (vídeo) ou do QLabel (foto/PDF/slide) — estilo vMix Output.
    """

    def __init__(self):
        super().__init__()
        # Janela de projeção: sem moldura, acima de tudo, ferramenta
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setStyleSheet("background:#000;")
        self.setContentsMargins(0, 0, 0, 0)
        # Superfície em tela cheia real (sem forçar 16:9 na janela do telão)
        self.surface = VideoSurface()
        self.aspect = AspectRatioBox(self.surface, aspect=0)  # 0 = preencher 100%
        c = QWidget()
        c.setStyleSheet("background:#000;")
        l = QVBoxLayout(c)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(0)
        l.addWidget(self.aspect)
        self.setCentralWidget(c)
        self.content = c
        self._screen_idx = 0
        self._on_geometry_change = None  # callback do StudioWindow

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(e)

    def mouseDoubleClickEvent(self, e):
        # double-click não tira do ar (evita acidente); use o botão Fullscreen
        super().mouseDoubleClickEvent(e)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        try:
            self.aspect._layout_child()
        except Exception as e:
            print("[OutputWindow.resizeEvent]", e)
        if callable(self._on_geometry_change):
            try:
                self._on_geometry_change()
            except Exception as e:
                print("[OutputWindow.resizeEvent]", e)

    def showEvent(self, event):
        super().showEvent(event)
        try:
            self.aspect._layout_child()
        except Exception as e:
            print("[OutputWindow.showEvent]", e)
        if callable(self._on_geometry_change):
            try:
                self._on_geometry_change()
            except Exception as e:
                print("[OutputWindow.showEvent]", e)

    def move_to_screen(self, idx, fullscreen=True, soft=False):
        """TELÃO limpo: coloca a janela no monitor e, se pedido, fullscreen.

        soft é ignorado (API antiga). Sem ciclos hide/show extras.
        """
        screens = QGuiApplication.screens()
        if not screens:
            return
        idx = max(0, min(int(idx), len(screens) - 1))
        self._screen_idx = idx
        target = screens[idx]
        geo = target.geometry()
        print(f"[TELÃO] monitor {idx+1} {geo.width()}x{geo.height()} ({geo.x()},{geo.y()})")

        try:
            if self.isFullScreen():
                self.showNormal()
        except Exception as e:
            print("[OutputWindow.move_to_screen]", e)

        try:
            self.setGeometry(geo)
        except Exception as e:
            print("[OutputWindow.move_to_screen]", e)
        try:
            self.setScreen(target)
        except Exception as e:
            print("[OutputWindow.move_to_screen]", e)

        if fullscreen:
            self.showFullScreen()
        else:
            self.show()
        try:
            if self.windowHandle():
                self.windowHandle().setScreen(target)
            self.setGeometry(geo)
            if fullscreen and not self.isFullScreen():
                self.showFullScreen()
        except Exception as e:
            print("[OutputWindow.move_to_screen]", e)
        try:
            self.raise_()
        except Exception as e:
            print("[OutputWindow.move_to_screen]", e)

    def _lock_fullscreen(self, geo, target):
        try:
            self.setGeometry(geo)
            if target is not None:
                try:
                    self.setScreen(target)
                except Exception as e:
                    print("[OutputWindow._lock_fullscreen]", e)
            if not self.isFullScreen():
                self.showFullScreen()
        except Exception as e:
            print("[OutputWindow._lock_fullscreen]", e)



# ============================================================
# STUDIO PRINCIPAL
# ============================================================


class TickSlider(QSlider):
    """Timeline com risquinhos clicáveis — handle somente retangular."""

    def __init__(self, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self.setRange(0, 1000)
        self.setFixedHeight(18)
        self.setTickPosition(QSlider.NoTicks)
        self.setCursor(Qt.PointingHandCursor)
        self._marks = 40
        # Esconde bolinha nativa do Qt
        self.setStyleSheet("""
            QSlider::groove:horizontal { background: transparent; height: 14px; border: none; }
            QSlider::handle:horizontal {
                background: transparent; border: none; width: 0px; height: 0px; margin: 0;
            }
            QSlider::sub-page:horizontal, QSlider::add-page:horizontal { background: transparent; }
        """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.width() > 8:
            x = event.position().x() if hasattr(event, "position") else event.x()
            usable = max(1.0, float(self.width() - 8))
            ratio = max(0.0, min(1.0, (float(x) - 4.0) / usable))
            val = int(round(self.minimum() + ratio * (self.maximum() - self.minimum())))
            self.sliderPressed.emit()
            self.setValue(val)
            self.sliderMoved.emit(self.value())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton and self.width() > 8:
            x = event.position().x() if hasattr(event, "position") else event.x()
            usable = max(1.0, float(self.width() - 8))
            ratio = max(0.0, min(1.0, (float(x) - 4.0) / usable))
            val = int(round(self.minimum() + ratio * (self.maximum() - self.minimum())))
            if val != self.value():
                self.setValue(val)
                self.sliderMoved.emit(self.value())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            try:
                self.sliderReleased.emit()
            except Exception:
                pass
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        if w < 8:
            return
        groove_y = h // 2
        p.setPen(QColor(70, 78, 90))
        p.drawLine(4, groove_y, w - 4, groove_y)
        n = self._marks
        for i in range(n + 1):
            x = 4 + int(i * (w - 8) / n)
            if i % 5 == 0:
                p.setPen(QColor(160, 170, 185))
                p.drawLine(x, groove_y - 5, x, groove_y + 5)
            else:
                p.setPen(QColor(100, 110, 125))
                p.drawLine(x, groove_y - 3, x, groove_y + 3)
        mn, mx = self.minimum(), self.maximum()
        if mx > mn:
            hx = 4 + int((self.value() - mn) / (mx - mn) * (w - 8))
            p.fillRect(hx - 3, groove_y - 7, 7, 14, QColor(230, 235, 245))
            p.setPen(QColor(40, 45, 55))
            p.drawRect(hx - 3, groove_y - 7, 7, 14)




class FrameCrossfadeEngine:
    """Crossfade real entre frames de dois vídeos, usado durante TAKE.

    O MPV continua sendo o motor de reprodução normal. Durante a transição,
    dois decodificadores OpenCV fornecem os frames que são mesclados em uma
    camada visual sobre o PGM e, quando aberta, sobre o telão. Ao terminar,
    o MPV assume o vídeo de destino normalmente.

    A leitura é limitada à cadência do vídeo e a resolução de trabalho é
    reduzida apenas durante a transição para evitar bloquear a interface.
    """
    def __init__(self, studio):
        self.studio = studio
        self.cap_a = None
        self.cap_b = None
        self.label_pgm = None
        self.label_out = None
        self.duration_ms = 800.0
        self.mode = "FADE"
        self.t0 = 0.0
        self.last_a = None
        self.last_b = None
        self.frame_interval = 1.0 / 30.0
        self.last_decode_t = 0.0
        self.target_start_ms = 0.0
        self.running = False
        self._rot_a = 0
        self._rot_b = 0

    @staticmethod
    def _open_cap(path):
        """VideoCapture com rotação de celular tratada.

        Retorna (cap, rot_manual): se o backend não aplicar o
        metadado de rotação, rot_manual diz como girar cada quadro.
        """
        cap = cv2.VideoCapture(str(split_media_ref(path)[0]))
        rot = 0
        try:
            meta = float(cap.get(cv2.CAP_PROP_ORIENTATION_META) or 0)
            cap.set(cv2.CAP_PROP_ORIENTATION_AUTO, 1)
            auto_on = float(cap.get(cv2.CAP_PROP_ORIENTATION_AUTO) or 0) >= 1.0
            if meta and not auto_on:
                rot = (360 - int(round(meta))) % 360
        except Exception:
            pass
        return cap, rot

    def _make_label(self, parent):
        if parent is None:
            return None
        lab = QLabel(parent)
        lab.setStyleSheet("background:#000;")
        lab.setAlignment(Qt.AlignCenter)
        lab.setScaledContents(True)
        lab.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        lab.hide()
        return lab

    def _ensure_labels(self):
        if self.label_pgm is None:
            self.label_pgm = self._make_label(getattr(self.studio, "_pgm_vid", None))
        if self.label_out is None:
            ow = getattr(self.studio, "output_window", None)
            self.label_out = self._make_label(getattr(ow, "content", None))

    def _resize_labels(self):
        # Só reaplica geometria quando o tamanho muda de verdade
        # (antes: setGeometry+raise a cada frame = thrash de layout).
        for lab in (self.label_pgm, self.label_out):
            if lab is not None:
                try:
                    rect = lab.parentWidget().rect()
                    if lab.geometry() != rect:
                        lab.setGeometry(rect)
                    lab.raise_()
                except Exception:
                    pass

    @staticmethod
    def _prepare_frame(frame, max_width=1280):
        if frame is None:
            return None
        try:
            h, w = frame.shape[:2]
            if w > max_width:
                nh = max(1, int(h * max_width / w))
                frame = cv2.resize(frame, (max_width, nh), interpolation=cv2.INTER_AREA)
        except Exception:
            pass
        return frame

    def start(self, old_path, new_path, mode, duration_ms):
        if not CV2_OK or not old_path or not new_path:
            return False
        try:
            self.stop()
            self.cap_a, self._rot_a = self._open_cap(old_path)
            self.cap_b, self._rot_b = self._open_cap(new_path)
            if not self.cap_a.isOpened() or not self.cap_b.isOpened():
                self.stop()
                return False
            fps_a = float(self.cap_a.get(cv2.CAP_PROP_FPS) or 0)
            fps_b = float(self.cap_b.get(cv2.CAP_PROP_FPS) or 0)
            fps_vals = [v for v in (fps_a, fps_b) if 8.0 <= v <= 60.0]
            fps = min(fps_vals) if fps_vals else 30.0
            self.frame_interval = 1.0 / max(15.0, min(60.0, fps))
            try:
                pos_ms = float(self.studio.pgm.time() or 0)
            except Exception:
                pos_ms = 0.0
            try:
                marks = self.studio._get_marks(new_path)
                self.target_start_ms = float((marks or {}).get("in") or 0)
            except Exception:
                self.target_start_ms = 0.0
            try:
                self.cap_a.set(cv2.CAP_PROP_POS_MSEC, max(0.0, pos_ms))
                self.cap_b.set(cv2.CAP_PROP_POS_MSEC, max(0.0, self.target_start_ms))
            except Exception:
                pass
            ok_a, frame_a = self.cap_a.read()
            ok_b, frame_b = self.cap_b.read()
            if not ok_a or frame_a is None or not ok_b or frame_b is None:
                self.stop()
                return False
            self.last_a = self._prepare_frame(
                _fader_rotate_array(frame_a, self._rot_a) if self._rot_a else frame_a
            )
            self.last_b = self._prepare_frame(
                _fader_rotate_array(frame_b, self._rot_b) if self._rot_b else frame_b
            )
            self.mode = str(mode or "FADE").upper()
            self.duration_ms = max(250.0, min(5000.0, float(duration_ms or 800)))
            self.t0 = time.perf_counter()
            self.last_decode_t = self.t0
            self._ensure_labels()
            self._resize_labels()
            if self.label_pgm is None:
                self.stop()
                return False
            for lab in (self.label_pgm, self.label_out):
                if lab is not None:
                    lab.show()
                    lab.raise_()
            self.running = True
            return True
        except Exception as e:
            print("[crossfade] open:", e)
            self.stop()
            return False

    @staticmethod
    def _smooth(t):
        t = max(0.0, min(1.0, float(t)))
        return t * t * (3.0 - 2.0 * t)

    def _blend(self, a, b, alpha):
        try:
            if a is None or b is None:
                return None
            if a.shape[:2] != b.shape[:2]:
                b = cv2.resize(b, (a.shape[1], a.shape[0]), interpolation=cv2.INTER_AREA)
            if self.mode == "DIP":
                if alpha < 0.5:
                    k = self._smooth(alpha * 2.0)
                    return cv2.addWeighted(a, 1.0-k, np.zeros_like(a), k, 0.0)
                k = self._smooth((alpha-0.5) * 2.0)
                return cv2.addWeighted(np.zeros_like(b), 1.0-k, b, k, 0.0)
            return cv2.addWeighted(a, 1.0-alpha, b, alpha, 0.0)
        except Exception:
            return None

    def _to_qimage(self, frame):
        try:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb.shape
            return QImage(rgb.data, w, h, ch*w, QImage.Format_RGB888).copy()
        except Exception:
            return None

    def step(self):
        if not self.running or self.cap_a is None or self.cap_b is None:
            return True
        now = time.perf_counter()
        elapsed_s = now - self.t0
        p = max(0.0, min(1.0, elapsed_s * 1000.0 / self.duration_ms))
        # Decodifica na cadência do material; o timer Qt pode atualizar a
        # opacidade mais frequentemente sem avançar os vídeos artificialmente.
        if now - self.last_decode_t >= self.frame_interval:
            ok_a, a = self.cap_a.read()
            ok_b, b = self.cap_b.read()
            if ok_a and a is not None:
                self.last_a = self._prepare_frame(
                    _fader_rotate_array(a, self._rot_a) if self._rot_a else a
                )
            if ok_b and b is not None:
                self.last_b = self._prepare_frame(
                    _fader_rotate_array(b, self._rot_b) if self._rot_b else b
                )
            self.last_decode_t = now
        frame = self._blend(self.last_a, self.last_b, self._smooth(p))
        qi = self._to_qimage(frame) if frame is not None else None
        if qi is not None:
            pix = QPixmap.fromImage(qi)
            for lab in (self.label_pgm, self.label_out):
                if lab is not None and lab.isVisible():
                    lab.setPixmap(pix)
                    self._resize_labels()
        return p >= 1.0

    def stop(self):
        self.running = False
        for cap in (self.cap_a, self.cap_b):
            try:
                if cap is not None:
                    cap.release()
            except Exception:
                pass
        self.cap_a = self.cap_b = None
        self.last_a = self.last_b = None
        for lab in (self.label_pgm, self.label_out):
            if lab is not None:
                try:
                    lab.clear()
                    lab.hide()
                except Exception:
                    pass


class SafeFadeController:
    """Transição FADE/DIP estável para as superfícies nativas do MPV.

    Usa uma cortina preta independente para evitar flicker/rebind da superfície
    nativa. O áudio do PGM acompanha a transição: reduz suavemente antes da
    troca e aumenta suavemente depois dela quando o destino é um vídeo.
    """
    def __init__(self, studio):
        self.studio = studio
        self.overlays = []
        self._overlay_targets = []  # [(widget, overlay)] p/ seguir a janela
        self.timer = QTimer(studio)
        self.timer.setInterval(16)  # ~60 atualizações/s
        self.timer.timeout.connect(self.step)
        self.running = False
        self.duration_ms = 900.0
        self.t0 = 0.0
        self.switched = False
        self.target = None
        self.transition = "FADE"
        self.audio_start_volume = 0.0
        self.audio_target_volume = 0.0
        self.target_has_audio = False

    def _make_overlay(self, rect):
        if rect is None or rect.width() < 20 or rect.height() < 20:
            return None
        w = QWidget(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        w.setAttribute(Qt.WA_TranslucentBackground, True)
        w.setStyleSheet("background:#000000;")
        w.setGeometry(rect)
        w.setWindowOpacity(0.0)
        w.show()
        w.raise_()
        return w

    def _target_rect(self, widget):
        try:
            if widget is None or not widget.isVisible():
                return None
            r = widget.rect()
            p = widget.mapToGlobal(QPoint(0, 0))
            return QRect(p.x(), p.y(), r.width(), r.height())
        except Exception:
            return None

    @staticmethod
    def curtain_opacity(p):
        """Opacidade da cortina PRETA: 0→1 (fecha), troca, 1→0 (abre).

        v3.2.0: a fórmula antiga era invertida (1-ease nas duas
        metades): a cortina nascia preta cheia, abria sobre o vídeo
        que sai e saltava p/ preto no meio — percebido como o vídeo
        perdendo a cor/escurecendo antes da troca.
        """
        p = max(0.0, min(1.0, float(p)))
        if p < 0.5:
            return SafeFadeController._ease(p * 2.0)
        return 1.0 - SafeFadeController._ease((p - 0.5) * 2.0)

    @staticmethod
    def _ease(t):
        """Smoothstep: aceleração e desaceleração sem degraus no início/fim."""
        t = max(0.0, min(1.0, float(t)))
        return t * t * (3.0 - 2.0 * t)

    def _set_pgm_volume(self, value):
        try:
            pgm = getattr(self.studio, "pgm", None)
            if pgm is not None:
                pgm.set_volume(max(0, min(100, int(round(value)))))
        except Exception as e:
            print("[fade audio]", e)

    def _configured_volume(self):
        try:
            return max(0.0, min(100.0, float(self.studio.pgm_vol.value())))
        except Exception:
            try:
                return max(0.0, min(100.0, float(self.studio.pgm.get_volume())))
            except Exception:
                return 100.0

    def start(self, target_path, duration_ms, transition="FADE"):
        # Se uma transição anterior ainda estiver ativa, finalize-a restaurando
        # o nível configurado antes de capturar o volume inicial desta transição.
        self.stop(restore_audio=True)
        self.target = target_path
        self.transition = str(transition or "FADE").upper()
        # Duração limitada para impedir transições acidentais quase instantâneas
        # ou tão longas que pareçam congelamento.
        self.duration_ms = max(300.0, min(5000.0, float(duration_ms or 900)))
        self.t0 = time.perf_counter()
        self.switched = False
        self.overlays = []
        self._overlay_targets = []
        try:
            pgm = getattr(self.studio, "pgm", None)
            self.audio_start_volume = float(pgm.get_volume()) if pgm is not None else 0.0
        except Exception:
            self.audio_start_volume = self._configured_volume()
        self.audio_target_volume = self._configured_volume()
        try:
            # Câmeras podem fornecer áudio dependendo da entrada selecionada.
            self.target_has_audio = media_kind(target_path) in ("video", "camera")
        except Exception:
            self.target_has_audio = False

        try:
            w_pgm = getattr(self.studio, "pgm_aspect", None)
            ov = self._make_overlay(self._target_rect(w_pgm))
            if ov:
                self.overlays.append(ov)
                self._overlay_targets.append((w_pgm, ov))
        except Exception:
            pass
        try:
            if self.studio._telao_is_open():
                w_out = getattr(getattr(self.studio, "output_window", None), "aspect", None)
                ov = self._make_overlay(self._target_rect(w_out))
                if ov:
                    self.overlays.append(ov)
                    self._overlay_targets.append((w_out, ov))
        except Exception:
            pass
        if not self.overlays:
            self.target = None
            return False
        self.running = True
        self.timer.start()
        return True

    def step(self):
        if not self.running:
            self.timer.stop()
            return
        p = (time.perf_counter() - self.t0) * 1000.0 / self.duration_ms
        p = max(0.0, min(1.0, p))

        # Fecha a cortina até preto, troca no centro e abre suavemente.
        opacity = self.curtain_opacity(p)
        for widget, ov in list(self._overlay_targets):
            try:
                # cortina acompanha mover/redimensionar a janela
                rect = self._target_rect(widget)
                if rect is not None and ov.geometry() != rect:
                    ov.setGeometry(rect)
                ov.setWindowOpacity(max(0.0, min(1.0, opacity)))
                ov.raise_()
            except Exception:
                pass

        # Reduz o áudio antigo na saída e mantém silêncio no ponto de troca.
        if p < 0.5:
            audio_out = self._ease(p * 2.0)
            self._set_pgm_volume(self.audio_start_volume * (1.0 - audio_out))
        elif not self.switched:
            self._set_pgm_volume(0)

        if p >= 0.5 and not self.switched:
            self.switched = True
            try:
                self.studio._do_cut_impl(self.target)
            except Exception as e:
                print("[safe fade cut]", e)
            # O CUT pode reconfigurar o volume. Volta ao silêncio no ponto
            # central para evitar um salto audível antes da rampa de entrada.
            if self.target_has_audio:
                self._set_pgm_volume(0)

        if p >= 0.5 and self.target_has_audio:
            audio_in = self._ease((p - 0.5) * 2.0)
            self._set_pgm_volume(self.audio_target_volume * audio_in)

        if p >= 1.0:
            # Sempre restaura o nível configurado, inclusive ao transicionar
            # para imagem/PDF/slide/cenário sem áudio. Sem isso, uma próxima
            # reprodução pode herdar volume zero após o fade para uma imagem.
            self._set_pgm_volume(self.audio_target_volume)
            self.stop(restore_audio=False)

    def stop(self, restore_audio=True):
        was_running = self.running
        self.running = False
        try:
            self.timer.stop()
        except Exception:
            pass
        for ov in self.overlays:
            try:
                ov.hide()
                ov.close()
                ov.deleteLater()
            except Exception:
                pass
        self.overlays = []
        self._overlay_targets = []
        self.target = None
        if restore_audio and was_running:
            # Não deixa o áudio em volume baixo se o operador cancelar o fade.
            self._set_pgm_volume(self._configured_volume())


# ============================================================
# FADER GPU — transição real PVW→PGM estilo vMix/OBS (v2.0.0)
# ------------------------------------------------------------
# Substitui, como caminho principal do TAKE FADE/DIP, o crossfade
# OpenCV na thread da GUI (só vídeo→vídeo, máx. 1280px) e a cortina
# preta do SafeFadeController (FADE virava DIP para preto).
#
# Como funciona:
# - Dois overlays opacos top-level (PGM e TELÃO, quando aberto)
#   exatamente sobre a área do quadro, compondo as duas fontes na
#   GPU (QOpenGLWidget + shader) com letterbox por fonte. Se o
#   OpenGL não estiver disponível, o mesmo motor usa overlay raster
#   (QPainter) — continua sendo crossfade real, sem cortina.
# - Quadros de vídeo são decodificados em threads trabalhadoras
#   (OpenCV) com buffer adiantado e timestamps; a GUI nunca bloqueia.
#   Imagem/PDF/slide entram como quadro estático (QImage).
# - Primeiro quadro de saída/entrada vem de screenshot-raw do MPV
#   quando possível (zero pulo no início); no fim, o MPV assume por
#   baixo do overlay e o overlay só sai quando o quadro novo já
#   está no ar (ou timeout), sem flash.
# - Curva smootherstep (quintica) no TAKE automático; fader manual
#   (T-bar horizontal) acompanha a mão e, ao soltar, completa se
#   passar da metade ou volta sem cortar se não passar.
# - Áudio em crossfade real quando o deck PVW está com o alvo:
#   PGM abaixa e PVW sobe (equal-power), restaurando mute/PFL ao
#   final. Sem PVW, cai para o dip de áudio suavizado.
# - Qualquer falha (sem OpenCV p/ vídeo, codec ilegível, câmera,
#   cronômetro, erro de GL sem fallback raster) → o Studio volta
#   para o caminho antigo (FrameCrossfadeEngine/SafeFadeController).
#
# Interface esperada do "studio" (StudioWindow implementa; testes
# usam stub com os mesmos nomes):
#   _fader_surface_rects() -> [(chave, QRect global, aspecto)]
#   _fader_still_image(path) -> (QImage, aspecto_display, stretch)|None
#   _fader_video_aspect(path) -> (aspecto|None, stretch)
#   _fader_screenshot_out()/_fader_screenshot_in() -> QImage|None
#   _fader_marks_in_ms(path) -> int
#   _fader_pgm_time_ms() -> int
#   _fader_audio_begin(target) / _fader_audio_set(alpha)
#   _fader_audio_commit() / _fader_audio_cancel()
#   _fader_commit(target, elapsed_ms)
#   _fader_hold_done() -> bool
# ============================================================

FADER_MIN_MS = 120
FADER_MAX_MS = 5000
FADER_MAX_W = 1920          # teto de decodificação (documentado)
FADER_PREPARE_TIMEOUT_MS = 900
# Pré-decodificação: só mostra o overlay com um mínimo de quadros
# adiantados (ou após este teto de espera) p/ não faltar quadro no meio.
FADER_PREBUFFER_MS = 140
FADER_PREBUFFER_MAX_WAIT_MS = 320
# Espera do MPV assumir por baixo do overlay (que continua tocando o
# vídeo que entra); timeout maior que o da v2.0.0 porque o overlay
# não congela mais — flash é pior que segurar um pouco.
FADER_HOLD_TIMEOUT_MS = 750
FADER_RELEASE_FADE_MS = 80  # micro-fade do overlay só no timeout
FADER_KINDS = ("video", "image", "pdf", "slide")


def fader_smootherstep(t):
    """Curva quintica 6t^5-15t^4+10t^3: derivada zero nas pontas."""
    t = max(0.0, min(1.0, float(t)))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def fader_ease(t):
    """Curva do crossfade automático: cúbica suave 3t^2-2t^3.

    Escolha v2.1.0: a quintica (smootherstep) tem derivada máxima
    1,875 no centro e 'segura' demais nas pontas em fades curtos
    (500 ms) — a mistura parece demorar a começar e correr no meio.
    A cúbica tem derivada máxima 1,5, derivada zero nas pontas
    (sem degrau) e velocidade mais uniforme, mais perto da sensação
    do Fade do vMix. Alpha continua em espaço sRGB (como vMix/OBS
    compõem); sem correção gama p/ GL e raster ficarem idênticos.
    """
    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)


def fader_weights(mode, p, manual=False):
    """Pesos (saindo, entrando, alpha_ui) para progresso p em 0..1.

    v3.0.0: alpha LINEAR no tempo, como o Fade do OBS
    (lerp(a, b, t) em RGB sRGB) e os switchers clássicos. A curva
    suave (smoothstep) acelera o meio da transição em 1,5x e pode
    ser percebida como "pulo"; a maciez de verdade vem do pacing
    regular por vsync, não do easing. Manual: alpha = p (a mão é
    a curva). DIP: sai para preto na 1ª metade, entra do preto na
    2ª; no meio os dois pesos são 0 (preto de verdade).
    """
    p = max(0.0, min(1.0, float(p)))
    if str(mode or "FADE").upper() == "DIP":
        if p < 0.5:
            return (1.0 - p * 2.0, 0.0, p)
        return (0.0, (p - 0.5) * 2.0, p)
    return (1.0 - p, p, p)


def fader_letterbox_uv(src_aspect, surf_aspect, stretch=False):
    """(scale_x, scale_y, off_x, off_y) do quadro dentro da superfície.

    Coordenadas normalizadas com origem no canto superior esquerdo,
    iguais para o shader (GL) e para o overlay raster — o mesmo
    enquadramento que o MPV (keepaspect) e o QLabel (KeepAspectRatio)
    mostram, para a transição não 'pular' de tamanho.
    """
    if stretch or not src_aspect or not surf_aspect or src_aspect <= 0 or surf_aspect <= 0:
        return (1.0, 1.0, 0.0, 0.0)
    if src_aspect > surf_aspect:
        sy = surf_aspect / src_aspect
        return (1.0, sy, 0.0, (1.0 - sy) / 2.0)
    sx = src_aspect / surf_aspect
    return (sx, 1.0, (1.0 - sx) / 2.0, 0.0)


def fader_audio_gains(alpha):
    """Ganhos equal-power (saindo, entrando): sem 'buraco' no meio."""
    a = max(0.0, min(1.0, float(alpha)))
    return ((1.0 - a) ** 0.5, a ** 0.5)


class _FaderStillSource:
    """Fonte estática (imagem/PDF/slide já renderizado em QImage)."""

    def __init__(self, image, display_aspect=None, stretch=False):
        self._img = image
        self.display_aspect = display_aspect or (
            image.width() / max(1, image.height()) if image is not None else None
        )
        self.stretch = bool(stretch)
        self.failed = image is None or image.isNull()

    def wait_ready(self, timeout_s=0.0):
        return not self.failed

    def frame_at(self, elapsed_ms):
        return self._img

    def stop(self):
        pass

    def is_alive(self):
        return False


def _fader_rotate_array(arr, rotation_deg):
    """Gira o quadro (numpy HxWxC) p/ a orientação de exibição.

    rotation_deg é o ângulo do metadado (PyAV frame.rotation /
    equivalente): 90 -> gira 90° anti-horário, 270 -> horário.
    Mapeamento conferido empiricamente contra o MPV/OpenCV auto.
    """
    try:
        r = int(round(float(rotation_deg or 0))) % 360
    except Exception:
        return arr
    if r == 90:
        return np.ascontiguousarray(np.rot90(arr, 1))
    if r == 180:
        return np.ascontiguousarray(np.rot90(arr, 2))
    if r == 270:
        return np.ascontiguousarray(np.rot90(arr, -1))
    return arr


class _FaderVideoSource:
    """Decodifica vídeo em thread, adiantado, com timestamps.

    Decoder principal: PyAV (FFmpeg) — seek preciso, pts exatos,
    rotação de celular pelo metadado. Reserva: OpenCV (com rotação
    explícita). A GUI pede frame_at(elapsed_ms) e recebe o quadro
    mais recente com pts <= elapsed+offset (repetindo o último se o
    decoder atrasar — o alpha nunca trava). Nunca bloqueia a GUI;
    buffer limitado em tempo e contagem. Quadros em RGBA8888 (o
    upload GL e o raster não convertem nada na thread da GUI).
    """

    def __init__(self, path, start_ms=0, max_w=FADER_MAX_W, first_image=None):
        self.path = str(split_media_ref(path)[0])
        self.start_ms = max(0, int(start_ms or 0))
        self.max_w = int(max_w or FADER_MAX_W)
        self.display_aspect = None   # preenchido pelo studio (formato) ou nativo
        self._aspect_locked = False  # True quando o formato manda no aspecto
        self.stretch = False
        self.failed = False
        self.decoder_name = None     # "pyav" | "opencv" (diagnóstico)
        self.time_offset_ms = 0      # alinha a fonte ao relógio real (saída)
        self.underruns = 0           # vezes que faltou quadro novo
        self._last_frame_id = None
        self._lock = threading.Lock()
        self._buf = collections.deque()
        if first_image is not None and not first_image.isNull():
            self._buf.append((0, first_image))
            if self.display_aspect is None:
                self.display_aspect = first_image.width() / max(1, first_image.height())
        self._consumed_ms = 0
        self._stop = threading.Event()
        self._ready = threading.Event()
        if self._buf:
            self._ready.set()
        self._thread = threading.Thread(
            target=self._run, name="fader-decode", daemon=True
        )
        self._thread.start()

    # ---------- helpers (thread trabalhadora) ----------
    def _push(self, pts_ms, img):
        if img is None or img.isNull():
            return
        if not self._aspect_locked:
            # aspecto nativo vem do quadro decodificado (o screenshot
            # pode ter outra proporção, ex.: SAR anamórfico)
            self.display_aspect = img.width() / max(1, img.height())
        with self._lock:
            self._buf.append((float(pts_ms), img))
        self._ready.set()

    def _buffer_full(self):
        with self._lock:
            count = len(self._buf)
            ahead = (self._buf[-1][0] - self._consumed_ms) if self._buf else 0
        return count >= 36 or ahead > 600

    def _array_to_qimage(self, arr):
        """numpy RGBA (HxWx4) -> QImage RGBA8888, com teto de largura."""
        try:
            h, w = arr.shape[:2]
            scale = min(1.0, self.max_w / max(1, w), self.max_w / max(1, h))
            if scale < 1.0 and cv2 is not None:
                arr = cv2.resize(
                    arr,
                    (max(1, int(w * scale)), max(1, int(h * scale))),
                    interpolation=cv2.INTER_AREA,
                )
                h, w = arr.shape[:2]
            arr = np.ascontiguousarray(arr)
            return QImage(
                arr.data, w, h, int(arr.strides[0]), QImage.Format_RGBA8888
            ).copy()
        except Exception as e:
            print("[fader frame]", e)
            return None

    # ---------- PyAV (principal) ----------
    def _run_pyav(self):
        container = _av.open(self.path)
        try:
            stream = container.streams.video[0]
            try:
                stream.thread_type = "AUTO"
            except Exception:
                pass
            if self.start_ms > 0:
                try:
                    container.seek(
                        int((self.start_ms / 1000.0) / _av.time_base),
                        backward=True,
                    )
                except Exception as e:
                    print("[fader pyav seek]", e)
            self.decoder_name = "pyav"
            for frame in container.decode(stream):
                if self._stop.is_set():
                    break
                if frame.pts is None:
                    continue
                pts_ms = float(frame.pts * stream.time_base) * 1000.0 - self.start_ms
                if pts_ms < -1.0:
                    continue  # quadros antes do ponto pedido (seek p/ trás)
                while self._buffer_full() and not self._stop.is_set():
                    self._stop.wait(0.004)
                if self._stop.is_set():
                    break
                arr = frame.to_ndarray(format="rgba")
                rot = getattr(frame, "rotation", 0) or 0
                if rot:
                    arr = _fader_rotate_array(arr, rot)
                self._push(max(0.0, pts_ms), self._array_to_qimage(arr))
        finally:
            try:
                container.close()
            except Exception:
                pass

    # ---------- OpenCV (reserva) ----------
    def _run_opencv(self):
        cap = cv2.VideoCapture(self.path)
        try:
            if cap is None or not cap.isOpened():
                raise RuntimeError("VideoCapture não abriu")
            # Rotação de celular: pede ao backend p/ aplicar o
            # metadado; se ele não aplicar, gira manualmente.
            meta_rot = 0.0
            manual_rot = 0
            try:
                meta_rot = float(cap.get(cv2.CAP_PROP_ORIENTATION_META) or 0)
                cap.set(cv2.CAP_PROP_ORIENTATION_AUTO, 1)
                auto_on = float(cap.get(cv2.CAP_PROP_ORIENTATION_AUTO) or 0) >= 1.0
            except Exception:
                auto_on = False
            if meta_rot and not auto_on:
                # META é o ângulo horário do quadro guardado; p/
                # exibir gira o contrário (conferido empiricamente).
                manual_rot = (360 - int(round(meta_rot))) % 360
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0)
            if not (1.0 <= fps <= 240.0):
                fps = 30.0
            if self.start_ms > 0:
                try:
                    cap.set(cv2.CAP_PROP_POS_MSEC, float(self.start_ms))
                except Exception:
                    pass
            self.decoder_name = "opencv"
            idx = 0
            while not self._stop.is_set():
                if self._buffer_full():
                    self._stop.wait(0.004)
                    continue
                ok, frame = cap.read()
                if not ok or frame is None:
                    break  # fim do arquivo: mantém último quadro
                pts = idx * 1000.0 / fps
                try:
                    pos = float(cap.get(cv2.CAP_PROP_POS_MSEC) or 0) - self.start_ms
                    # POS_MSEC pós-leitura aponta p/ o próximo frame;
                    # aceita se estiver perto do esperado, senão idx/fps
                    if -50.0 <= pos <= pts + 1500.0:
                        pts = max(0.0, pos - 1000.0 / fps)
                except Exception:
                    pass
                arr = cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)
                if manual_rot:
                    arr = _fader_rotate_array(arr, manual_rot)
                self._push(pts, self._array_to_qimage(arr))
                idx += 1
        finally:
            try:
                cap.release()
            except Exception:
                pass

    def _run(self):
        try:
            if PYAV_OK and np is not None:
                try:
                    self._run_pyav()
                except Exception as e:
                    print("[fader pyav]", e)
                    if not self._stop.is_set() and CV2_OK:
                        print("[fader] PyAV falhou; tentando OpenCV")
                        self._run_opencv()
                    elif not self._buf:
                        self.failed = True
            elif CV2_OK:
                self._run_opencv()
            else:
                self.failed = True
        except Exception as e:
            print("[fader decode]", e)
            if not self._buf:
                self.failed = True
        finally:
            self._ready.set()

    # ---------- lado da GUI ----------
    def wait_ready(self, timeout_s=0.0):
        self._ready.wait(max(0.0, float(timeout_s or 0.0)))
        with self._lock:
            return (not self.failed) and len(self._buf) > 0

    def buffered_ms(self):
        """Quanto vídeo (ms) já está decodificado à frente do consumo."""
        with self._lock:
            if not self._buf:
                return 0
            return max(0, int(self._buf[-1][0] - self._consumed_ms))

    def frame_at(self, elapsed_ms):
        t = max(0, int(elapsed_ms or 0)) + int(self.time_offset_ms or 0)
        self._consumed_ms = t
        with self._lock:
            while len(self._buf) > 1 and self._buf[1][0] <= t:
                self._buf.popleft()
            img = self._buf[0][1] if self._buf else None
            # underrun: pediram quadro além do decodificado (e o
            # decoder ainda vive) — repete o último, alpha não trava
            if (
                img is not None
                and len(self._buf) == 1
                and self._buf[0][0] < t - 40
                and self._thread.is_alive()
                and id(img) == self._last_frame_id
            ):
                self.underruns += 1
            self._last_frame_id = id(img) if img is not None else None
            return img

    def stop(self):
        self._stop.set()
        try:
            if self._thread.is_alive():
                self._thread.join(timeout=0.6)
        except Exception:
            pass

    def is_alive(self):
        return self._thread.is_alive()


def _fader_overlay_flags():
    return (
        Qt.Tool
        | Qt.FramelessWindowHint
        | Qt.WindowStaysOnTopHint
        | Qt.WindowDoesNotAcceptFocus
    )


class _FaderRasterOverlay(QWidget):
    """Overlay de composição via QPainter (fallback sem OpenGL).

    Mesma matemática do shader (fader_weights/fader_letterbox_uv):
    fundo preto, fonte que sai com peso w_out, fonte que entra com
    peso w_in. Pixmaps escalados são cacheados por quadro/tamanho.
    """

    gl_failed = False

    def __init__(self):
        super().__init__(None, _fader_overlay_flags())
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setStyleSheet("background:#000;")
        self._img_out = None
        self._img_in = None
        self._asp_out = None
        self._asp_in = None
        self._str_out = False
        self._str_in = False
        self._w_out = 1.0
        self._w_in = 0.0
        self._cache = {}

    def set_frames(self, img_out, img_in, asp_out, asp_in, str_out, str_in):
        changed = img_out is not self._img_out or img_in is not self._img_in
        self._img_out, self._img_in = img_out, img_in
        self._asp_out, self._asp_in = asp_out, asp_in
        self._str_out, self._str_in = bool(str_out), bool(str_in)
        if changed:
            self.update()

    def set_weights(self, w_out, w_in):
        if abs(w_out - self._w_out) > 0.0005 or abs(w_in - self._w_in) > 0.0005:
            self._w_out, self._w_in = float(w_out), float(w_in)
            self.update()

    def _pixmap_fit(self, img, aspect, stretch):
        if img is None or img.isNull():
            return None, None
        W, H = max(1, self.width()), max(1, self.height())
        sx, sy, ox, oy = fader_letterbox_uv(aspect, W / H, stretch)
        rect = QRect(int(ox * W), int(oy * H), max(1, int(sx * W)), max(1, int(sy * H)))
        key = (id(img), rect.width(), rect.height())
        pix = self._cache.get(key)
        if pix is None:
            if len(self._cache) > 8:
                self._cache.clear()
            pix = QPixmap.fromImage(
                img.scaled(rect.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            )
            self._cache[key] = pix
        return pix, rect

    def paintEvent(self, event):
        p = QPainter(self)
        try:
            p.fillRect(self.rect(), QColor(0, 0, 0))
            for img, asp, st, w in (
                (self._img_out, self._asp_out, self._str_out, self._w_out),
                (self._img_in, self._asp_in, self._str_in, self._w_in),
            ):
                if w <= 0.001:
                    continue
                pix, rect = self._pixmap_fit(img, asp, st)
                if pix is not None:
                    p.setOpacity(max(0.0, min(1.0, w)))
                    p.drawPixmap(rect, pix)
            p.setOpacity(1.0)
        finally:
            p.end()


try:
    from PySide6.QtOpenGLWidgets import QOpenGLWidget as _QOpenGLWidget
    from PySide6.QtOpenGL import (
        QOpenGLShader as _QOpenGLShader,
        QOpenGLShaderProgram as _QOpenGLShaderProgram,
        QOpenGLTexture as _QOpenGLTexture,
        QOpenGLBuffer as _QOpenGLBuffer,
    )
    from PySide6.QtGui import QOpenGLContext as _QOpenGLContext
    from PySide6.QtGui import QOffscreenSurface as _QOffscreenSurface
    from PySide6.QtGui import QSurfaceFormat as _QSurfaceFormat

    _FADER_GL_IMPORT_OK = True
except Exception as _e:  # pragma: no cover - depende da instalação
    print("[fader] QtOpenGL indisponível:", _e)
    _QOpenGLWidget = None
    _FADER_GL_IMPORT_OK = False


def _fader_gl_probe():
    """True se dá para criar contexto OpenGL nesta máquina/sessão.

    Evita mostrar overlay preto se o GL estiver quebrado: sem GL,
    o motor usa o overlay raster (crossfade real do mesmo jeito).
    """
    if not _FADER_GL_IMPORT_OK:
        return False
    try:
        fmt = _QSurfaceFormat()
        fmt.setProfile(_QSurfaceFormat.CompatibilityProfile)
        surf = _QOffscreenSurface()
        surf.setFormat(fmt)
        surf.create()
        ctx = _QOpenGLContext()
        ctx.setFormat(fmt)
        ok = bool(ctx.create() and ctx.isValid())
        if ok:
            ctx.doneCurrent()
        surf.destroy()
        return ok
    except Exception as e:
        print("[fader] probe GL falhou:", e)
        return False


if _FADER_GL_IMPORT_OK:

    class _FaderGlOverlay(_QOpenGLWidget):
        """Overlay de composição na GPU: duas texturas + shader."""

        _VS = (
            "attribute vec2 pos; attribute vec2 uv; varying vec2 vUv;\n"
            "void main(){ vUv = uv; gl_Position = vec4(pos, 0.0, 1.0); }\n"
        )
        _FS = (
            "uniform sampler2D texOut; uniform sampler2D texIn;\n"
            "uniform float wOut; uniform float wIn;\n"
            "uniform vec4 fitOut; uniform vec4 fitIn;\n"  # scale.xy, off.xy
            "varying vec2 vUv;\n"
            "vec3 sampleFit(sampler2D tex, vec4 fit){\n"
            "  vec2 uv = (vUv - fit.zw) / fit.xy;\n"
            "  if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0)\n"
            "    return vec3(0.0);\n"
            "  return texture2D(tex, uv).rgb;\n"
            "}\n"
            "void main(){\n"
            "  vec3 c = sampleFit(texOut, fitOut) * wOut\n"
            "         + sampleFit(texIn, fitIn) * wIn;\n"
            "  gl_FragColor = vec4(c, 1.0);\n"
            "}\n"
        )
        # quad com uv origem no canto superior esquerdo (igual ao raster);
        # upload cru da QImage: primeira linha (topo) fica em t=0.
        _VERTS = (
            -1.0, 1.0, 0.0, 0.0,
            1.0, 1.0, 1.0, 0.0,
            -1.0, -1.0, 0.0, 1.0,
            1.0, -1.0, 1.0, 1.0,
        )

        def __init__(self):
            super().__init__(None, _fader_overlay_flags())
            self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            self.setAttribute(Qt.WA_ShowWithoutActivating, True)
            try:
                fmt = _QSurfaceFormat()
                fmt.setProfile(_QSurfaceFormat.CompatibilityProfile)
                fmt.setSwapInterval(1)
                self.setFormat(fmt)
            except Exception:
                pass
            self.gl_failed = False
            self._gl_ready = False
            self._prog = None
            self._buf = None
            self._tex = [None, None]
            self._tex_size = [(0, 0), (0, 0)]
            self._img = [None, None]
            self._img_dirty = [False, False]
            self._asp = [None, None]
            self._str = [False, False]
            self._w = (1.0, 0.0)

        def set_frames(self, img_out, img_in, asp_out, asp_in, str_out, str_in):
            for i, img in enumerate((img_out, img_in)):
                if img is not self._img[i]:
                    self._img[i] = img
                    self._img_dirty[i] = True
            self._asp = [asp_out, asp_in]
            self._str = [bool(str_out), bool(str_in)]
            self.update()

        def set_weights(self, w_out, w_in):
            if abs(w_out - self._w[0]) > 0.0005 or abs(w_in - self._w[1]) > 0.0005:
                self._w = (float(w_out), float(w_in))
                self.update()

        def initializeGL(self):
            try:
                prog = _QOpenGLShaderProgram(self)
                ok = prog.addShaderFromSourceCode(_QOpenGLShader.Vertex, self._VS)
                ok = prog.addShaderFromSourceCode(_QOpenGLShader.Fragment, self._FS) and ok
                ok = prog.link() and ok
                if not ok:
                    print("[fader] shader:", prog.log())
                    self.gl_failed = True
                    return
                self._prog = prog
                import struct as _struct

                buf = _QOpenGLBuffer(_QOpenGLBuffer.VertexBuffer)
                buf.create()
                buf.bind()
                data = _struct.pack("16f", *self._VERTS)
                buf.allocate(data, len(data))
                buf.release()
                self._buf = buf
                for i in (0, 1):
                    tex = _QOpenGLTexture(_QOpenGLTexture.Target2D)
                    tex.create()
                    tex.setMinificationFilter(_QOpenGLTexture.Linear)
                    tex.setMagnificationFilter(_QOpenGLTexture.Linear)
                    tex.setWrapMode(_QOpenGLTexture.ClampToEdge)
                    self._tex[i] = tex
                self._gl_ready = True
            except Exception as e:
                print("[fader] initializeGL:", e)
                self.gl_failed = True

        def _upload(self, i):
            img = self._img[i]
            tex = self._tex[i]
            if img is None or img.isNull() or tex is None:
                return
            try:
                # quadros do fader já nascem RGBA8888: sem conversão
                # na thread da GUI (só converte still/screenshot legado)
                rgba = img if img.format() == QImage.Format_RGBA8888 else img.convertToFormat(QImage.Format_RGBA8888)
                w, h = rgba.width(), rgba.height()
                tex.bind()
                if self._tex_size[i] != (w, h):
                    tex.destroy()
                    tex.create()
                    tex.setMinificationFilter(_QOpenGLTexture.Linear)
                    tex.setMagnificationFilter(_QOpenGLTexture.Linear)
                    tex.setWrapMode(_QOpenGLTexture.ClampToEdge)
                    tex.setSize(w, h)
                    tex.setFormat(_QOpenGLTexture.RGBA8_UNorm)
                    tex.allocateStorage()
                    self._tex_size[i] = (w, h)
                tex.setData(
                    0, _QOpenGLTexture.RGBA, _QOpenGLTexture.UInt8,
                    bytes(rgba.bits()),
                )
                tex.release()
                self._img_dirty[i] = False
            except Exception as e:
                print("[fader] upload textura:", e)
                self.gl_failed = True

        def paintGL(self):
            try:
                f = self.context().functions()
                dpr = self.devicePixelRatioF() or 1.0
                f.glViewport(0, 0, int(self.width() * dpr), int(self.height() * dpr))
                f.glClearColor(0.0, 0.0, 0.0, 1.0)
                f.glClear(0x00004000)  # GL_COLOR_BUFFER_BIT
                if not self._gl_ready or self._prog is None:
                    return
                for i in (0, 1):
                    if self._img_dirty[i]:
                        self._upload(i)
                surf_asp = self.width() / max(1, self.height())
                prog = self._prog
                prog.bind()
                for i, name in enumerate(("texOut", "texIn")):
                    if self._tex[i] is not None:
                        self._tex[i].bind(i)
                    prog.setUniformValue(name, i)
                prog.setUniformValue("wOut", float(self._w[0]))
                prog.setUniformValue("wIn", float(self._w[1]))
                for i, name in enumerate(("fitOut", "fitIn")):
                    sx, sy, ox, oy = fader_letterbox_uv(
                        self._asp[i], surf_asp, self._str[i]
                    )
                    prog.setUniformValue(name, float(sx), float(sy), float(ox), float(oy))
                self._buf.bind()
                prog.enableAttributeArray("pos")
                prog.enableAttributeArray("uv")
                prog.setAttributeBuffer("pos", 0x1406, 0, 2, 16)  # GL_FLOAT
                prog.setAttributeBuffer("uv", 0x1406, 8, 2, 16)
                f.glDrawArrays(0x0005, 0, 4)  # GL_TRIANGLE_STRIP
                prog.disableAttributeArray("pos")
                prog.disableAttributeArray("uv")
                self._buf.release()
                prog.release()
            except Exception as e:
                print("[fader] paintGL:", e)
                self.gl_failed = True

else:
    _FaderGlOverlay = None


class GpuFaderEngine(QObject):
    """Motor de transição PVW→PGM (automática e manual).

    Estados: idle → preparing → running → holding → idle.
    Sinais: progress_changed(alpha), finished(completed),
    failed() quando nem chegou a mostrar overlay (Studio cai para
    o caminho antigo sem o operador perceber buraco).
    """

    progress_changed = Signal(float)
    finished = Signal(bool)
    failed = Signal()

    _gl_probe_cache = None

    def __init__(self, studio, overlay_factory=None):
        super().__init__(studio if isinstance(studio, QObject) else None)
        self.studio = studio
        self._overlay_factory = overlay_factory
        self.state = "idle"
        self.mode = "FADE"
        self.prev_path = None
        self.target_path = None
        self.alpha = 0.0
        self._p = 0.0
        self._manual = False
        self._manual_target_p = 0.0
        self._duration_ms = 500.0
        self._src_out = None
        self._src_in = None
        self._overlays = {}          # chave -> overlay
        self._clock = QElapsedTimer()
        self._prepare_clock = QElapsedTimer()
        self._hold_clock = QElapsedTimer()
        self._anim = None            # (p0, p1, dur_ms, relógio)
        self._pending_release = False
        self._audio_begun = False
        self._committed = False
        self._release_clock = QElapsedTimer()
        self._last_tick_ms = 0
        self._last_sync_ms = -1000
        self._last_raise_ms = -1000
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.setInterval(8)
        self._timer.timeout.connect(self._tick)

    def _tick_interval_ms(self):
        """Intervalo do tick casado com a taxa da tela do Studio.

        Alpha é sempre calculado pelo relógio (nunca por passos),
        então o tick só decide quando redesenhar: 1x por vsync
        evita judder de desenhar 2x num refresh e 0 no seguinte.
        """
        try:
            screen = self.studio.screen() if hasattr(self.studio, "screen") else None
            rate = float(screen.refreshRate()) if screen is not None else 0.0
            if 24.0 <= rate <= 240.0:
                return max(4, min(17, int(round(1000.0 / rate))))
        except Exception:
            pass
        return 8

    # ---------- propriedades ----------
    @property
    def active(self):
        return self.state != "idle"

    @property
    def manual(self):
        return self._manual

    def elapsed_ms(self):
        if self.state in ("running", "holding", "releasing"):
            return int(self._clock.elapsed())
        return 0

    # ---------- preparação ----------
    def _make_source(self, path, incoming):
        kind = media_kind(path)
        if kind in ("image", "pdf", "slide"):
            got = self.studio._fader_still_image(path)
            if not got:
                return None
            img, aspect, stretch = got
            return _FaderStillSource(img, aspect, stretch)
        if kind == "video":
            if not (PYAV_OK or CV2_OK):
                return None
            start_ms = 0
            first = None
            try:
                if incoming:
                    start_ms = int(self.studio._fader_marks_in_ms(path) or 0)
                    first = self.studio._fader_screenshot_in()
                else:
                    start_ms = int(self.studio._fader_pgm_time_ms() or 0)
                    first = self.studio._fader_screenshot_out()
            except Exception as e:
                print("[fader] screenshot/posição:", e)
            max_w = FADER_MAX_W
            try:
                max_w = int(self.studio._fader_max_decode_w() or FADER_MAX_W)
            except Exception:
                pass
            src = _FaderVideoSource(
                path, start_ms=start_ms, max_w=max_w, first_image=first
            )
            try:
                aspect, stretch = self.studio._fader_video_aspect(path)
                if aspect:
                    src.display_aspect = aspect
                    src._aspect_locked = True
                src.stretch = bool(stretch)
            except Exception:
                pass
            return src
        return None

    def prepare(self, prev_path, target_path, mode):
        """Cria fontes/threads. False = tipo não suportado (fallback)."""
        if self.active:
            self.cancel()
        if media_kind(prev_path) not in FADER_KINDS:
            return False
        if media_kind(target_path) not in FADER_KINDS:
            return False
        self.mode = str(mode or "FADE").upper()
        if self.mode not in ("FADE", "DIP"):
            return False
        self.prev_path = prev_path
        self.target_path = target_path
        self._p = 0.0
        self.alpha = 0.0
        self._manual = False
        self._manual_target_p = 0.0
        self._anim = None
        self._pending_release = False
        self._audio_begun = False
        self._committed = False
        try:
            self._src_out = self._make_source(prev_path, incoming=False)
            self._src_in = self._make_source(target_path, incoming=True)
        except Exception as e:
            print("[fader] prepare:", e)
            self._src_out = self._src_in = None
        if self._src_out is None or self._src_in is None:
            self._stop_sources()
            self.state = "idle"
            return False
        self.state = "preparing"
        self._prepare_clock.start()
        self._timer.start()
        return True

    # ---------- comandos ----------
    def start_auto(self, duration_ms):
        self._manual = False
        self._duration_ms = float(
            max(FADER_MIN_MS, min(FADER_MAX_MS, float(duration_ms or 500)))
        )

    def set_duration(self, duration_ms):
        self._duration_ms = float(
            max(FADER_MIN_MS, min(FADER_MAX_MS, float(duration_ms or 500)))
        )

    def start_manual(self):
        self._manual = True
        self._manual_target_p = self._p

    def set_manual_p(self, p):
        self._manual_target_p = max(0.0, min(1.0, float(p)))
        # resposta imediata: não espera o próximo tick p/ redesenhar
        if self.state == "running" and self._manual:
            self._manual_step(force=True)

    def grab_manual(self):
        """Operador pegou o fader durante TAKE automático: mão manda."""
        if self.state in ("preparing", "running"):
            self._manual = True
            self._anim = None
            self._manual_target_p = self._p

    def release_manual(self):
        if self.state == "preparing":
            self._pending_release = True
            return
        if self.state != "running" or not self._manual:
            return
        self._manual = False
        if self._p >= 0.999:
            self._begin_commit()
        elif self._p >= 0.5:
            dur = max(120.0, self._duration_ms * (1.0 - self._p))
            self._anim = (self._p, 1.0, dur, self._now_ms())
        else:
            dur = max(120.0, self._duration_ms * self._p)
            self._anim = (self._p, 0.0, dur, self._now_ms())

    def finish_now(self):
        """TAKE/CUT durante a transição: completa já no alvo."""
        if self.state == "preparing":
            # ainda sem overlay: corta direto pelo Studio
            self._teardown(completed=True, commit=True)
        elif self.state == "running":
            self._p = 1.0
            self._apply_visual()
            self._begin_commit()

    def cancel(self):
        """Volta sem cortar, restaurando áudio/PVW (sem vazar nada)."""
        if self.state == "idle":
            return
        if self._committed:
            self._teardown(completed=True)
            return
        try:
            if self._audio_begun:
                self.studio._fader_audio_cancel()
        except Exception as e:
            print("[fader] audio cancel:", e)
        self._teardown(completed=False)

    # ---------- internos ----------
    def _now_ms(self):
        return int(self._clock.elapsed()) if self._clock.isValid() else 0

    def _stop_sources(self):
        for src in (self._src_out, self._src_in):
            try:
                if src is not None:
                    src.stop()
            except Exception as e:
                print("[fader src stop]", e)
        self._src_out = self._src_in = None

    def _make_overlay(self):
        if self._overlay_factory is not None:
            return self._overlay_factory()
        if GpuFaderEngine._gl_probe_cache is None:
            GpuFaderEngine._gl_probe_cache = _fader_gl_probe()
        if GpuFaderEngine._gl_probe_cache and _FaderGlOverlay is not None:
            return _FaderGlOverlay()
        return _FaderRasterOverlay()

    def _sync_overlays(self, force=False):
        """Cria/move/remove overlays conforme superfícies atuais.

        Com throttle: geometria/raise de janela top-level a cada tick
        (125x/s) fazia o compositor engasgar. Sincroniza no máximo a
        cada 100 ms (raise a cada 500 ms); criar/mostrar é imediato.
        """
        now = self._now_ms() if self._clock.isValid() else 0
        if not force and self._overlays and now - self._last_sync_ms < 100:
            return bool(self._overlays)
        self._last_sync_ms = now
        try:
            rects = self.studio._fader_surface_rects() or []
        except Exception as e:
            print("[fader] rects:", e)
            rects = []
        wanted = {}
        for key, rect, _asp in rects:
            if rect is not None and rect.width() >= 20 and rect.height() >= 20:
                wanted[key] = rect
        for key in list(self._overlays.keys()):
            if key not in wanted:
                ov = self._overlays.pop(key)
                try:
                    ov.hide()
                    ov.close()
                    ov.deleteLater()
                except Exception:
                    pass
        do_raise = force or now - self._last_raise_ms >= 500
        for key, rect in wanted.items():
            ov = self._overlays.get(key)
            if ov is None:
                ov = self._make_overlay()
                self._overlays[key] = ov
                ov.setGeometry(rect)
                ov.show()
                do_raise = True
            else:
                if ov.geometry() != rect:
                    ov.setGeometry(rect)
                if not ov.isVisible():
                    ov.show()
                    do_raise = True
            if do_raise:
                try:
                    ov.raise_()
                except Exception:
                    pass
        if do_raise:
            self._last_raise_ms = now
        return bool(self._overlays)

    def _swap_failed_gl_overlays(self):
        """Se o GL quebrou ao mostrar, troca p/ raster sem perder alpha."""
        for key, ov in list(self._overlays.items()):
            if getattr(ov, "gl_failed", False):
                print("[fader] GL falhou no overlay; usando raster")
                GpuFaderEngine._gl_probe_cache = False
                rect = ov.geometry()
                try:
                    ov.hide()
                    ov.close()
                    ov.deleteLater()
                except Exception:
                    pass
                novo = _FaderRasterOverlay()
                novo.setGeometry(rect)
                novo.show()
                novo.raise_()
                self._overlays[key] = novo

    def _apply_visual(self):
        elapsed = self.elapsed_ms()
        img_out = self._src_out.frame_at(elapsed) if self._src_out else None
        img_in = self._src_in.frame_at(elapsed) if self._src_in else None
        w_out, w_in, alpha = fader_weights(self.mode, self._p, manual=self._manual)
        self.alpha = alpha
        for ov in self._overlays.values():
            try:
                ov.set_frames(
                    img_out, img_in,
                    getattr(self._src_out, "display_aspect", None),
                    getattr(self._src_in, "display_aspect", None),
                    getattr(self._src_out, "stretch", False),
                    getattr(self._src_in, "stretch", False),
                )
                ov.set_weights(w_out, w_in)
            except Exception as e:
                print("[fader] overlay:", e)
        try:
            self.studio._fader_audio_set(alpha)
        except Exception as e:
            print("[fader] audio set:", e)
        self.progress_changed.emit(alpha)
        # mantém o relógio anti-zumbi do Studio fresco (arrasto longo)
        try:
            self.studio._transition_started_ts = time.time()
        except Exception:
            pass

    def _begin_running(self):
        # Alinha a fonte que sai ao PGM real: ela foi capturada no
        # prepare (screenshot/posição) e o PGM continuou tocando
        # durante a pré-decodificação. Sem o offset, o overlay
        # mostrava o vídeo atrasado = pulo de movimento no início.
        try:
            if self._src_out is not None:
                self._src_out.time_offset_ms = int(self._prepare_clock.elapsed())
        except Exception:
            pass
        self.state = "running"
        self._clock.start()
        self._last_tick_ms = 0
        self._last_sync_ms = -1000
        self._last_raise_ms = -1000
        try:
            self._timer.setInterval(self._tick_interval_ms())
        except Exception:
            pass
        try:
            self.studio._fader_audio_begin(self.target_path)
            self._audio_begun = True
        except Exception as e:
            print("[fader] audio begin:", e)
            self._audio_begun = False
        self._sync_overlays(force=True)
        self._apply_visual()
        if self._pending_release:
            self._pending_release = False
            self.release_manual()

    def _begin_commit(self):
        if self._committed:
            return
        self._committed = True
        self._p = 1.0
        self._apply_visual()
        elapsed = self.elapsed_ms()
        try:
            self.studio._fader_commit(self.target_path, elapsed)
        except Exception as e:
            print("[fader] commit:", e)
        try:
            if self._audio_begun:
                self.studio._fader_audio_commit()
        except Exception as e:
            print("[fader] audio commit:", e)
        self.state = "holding"
        self._hold_clock.start()

    def _teardown(self, completed, commit=False):
        self._timer.stop()
        if commit and not self._committed:
            self._committed = True
            try:
                self.studio._fader_commit(self.target_path, self.elapsed_ms())
            except Exception as e:
                print("[fader] commit (teardown):", e)
            try:
                if self._audio_begun:
                    self.studio._fader_audio_commit()
            except Exception as e:
                print("[fader audio commit]", e)
        # diagnóstico: faltou quadro no meio? (ajuda a investigar
        # engasgo relatado pelo operador, sem custo no caminho normal)
        try:
            under = sum(
                int(getattr(src, "underruns", 0) or 0)
                for src in (self._src_out, self._src_in)
                if src is not None
            )
            if under:
                print(f"[fader] underruns de decodificação: {under}")
        except Exception:
            pass
        for ov in list(self._overlays.values()):
            try:
                ov.setWindowOpacity(1.0)
            except Exception:
                pass
            try:
                ov.hide()
                ov.close()
                ov.deleteLater()
            except Exception:
                pass
        self._overlays = {}
        self._stop_sources()
        self.state = "idle"
        self._manual = False
        self._anim = None
        self.alpha = 0.0
        self._p = 0.0
        self.finished.emit(bool(completed))

    def _manual_step(self, force=False):
        """Acompanha a mão com suavização por tempo (não por tick).

        Constante de tempo ~12 ms: tira o tremor do mouse sem virar
        atraso perceptível, independente da taxa do tick/tela.
        """
        now = self._now_ms()
        dt = max(1, now - self._last_tick_ms) if not force else 8
        delta = self._manual_target_p - self._p
        if abs(delta) < 0.0015:
            self._p = self._manual_target_p
        else:
            import math as _math

            k = 1.0 - _math.exp(-dt / 12.0)
            self._p += delta * k
        if self._p >= 0.999 and self._manual_target_p >= 0.999:
            self._p = 1.0
            self._manual = False
            self._apply_visual()
            self._begin_commit()
            return True
        self._apply_visual()
        return False

    def _sources_prebuffered(self):
        """True quando dá p/ mostrar o overlay sem faltar quadro.

        Still conta como pronto; vídeo precisa de um mínimo
        decodificado à frente (ou o teto de espera estoura).
        """
        waited = self._prepare_clock.elapsed()
        for src in (self._src_out, self._src_in):
            if src is None or not src.wait_ready(0):
                return False
            buffered = src.buffered_ms() if hasattr(src, "buffered_ms") else 9999
            if buffered < FADER_PREBUFFER_MS and waited < FADER_PREBUFFER_MAX_WAIT_MS:
                return False
        return True

    def _sources_first_frames_ready(self):
        """Primeiros quadros dos dois lados já decodificados?"""
        for src in (self._src_out, self._src_in):
            if src is None or not src.wait_ready(0):
                return False
        return True

    def _tick(self):
        try:
            if self.state == "preparing":
                if self._sources_prebuffered():
                    self._begin_running()
                elif (self._prepare_clock.elapsed() > 450
                        and self._sources_first_frames_ready()):
                    # v3.2.0: não segurar o TAKE até 900 ms esperando
                    # buffer cheio se já há quadro p/ mostrar; o
                    # overlay continua decodificando durante o fade.
                    self._begin_running()
                elif self._prepare_clock.elapsed() > FADER_PREPARE_TIMEOUT_MS:
                    print("[fader] prepare timeout; fallback p/ caminho antigo")
                    self._timer.stop()
                    self._stop_sources()
                    self.state = "idle"
                    self.failed.emit()
                return
            if self.state == "holding":
                # Overlay CONTINUA tocando o vídeo que entra (alpha=1)
                # enquanto o MPV carrega/seek por baixo: sem congelar
                # no fim da transição nem pular ao revelar o MPV.
                self._sync_overlays()
                self._swap_failed_gl_overlays()
                self._apply_visual()
                done = False
                try:
                    done = bool(self.studio._fader_hold_done())
                except Exception:
                    done = False
                if done:
                    self._teardown(completed=True)
                elif self._hold_clock.elapsed() > FADER_HOLD_TIMEOUT_MS:
                    # MPV não confirmou o quadro: sai com micro-fade
                    # em vez de remoção seca (mascara flash/pulo).
                    self.state = "releasing"
                    self._release_clock.start()
                return
            if self.state == "releasing":
                self._apply_visual()
                k = self._release_clock.elapsed() / float(FADER_RELEASE_FADE_MS)
                if k >= 1.0:
                    self._teardown(completed=True)
                    return
                opacity = max(0.0, 1.0 - k)
                for ov in self._overlays.values():
                    try:
                        ov.setWindowOpacity(opacity)
                    except Exception:
                        pass
                return
            if self.state != "running":
                return
            self._sync_overlays()
            self._swap_failed_gl_overlays()
            now = self._now_ms()
            if self._anim is not None:
                p0, p1, dur, t0 = self._anim
                k = (now - t0) / max(1.0, dur)
                if k >= 1.0:
                    self._p = p1
                    self._anim = None
                    self._apply_visual()
                    if p1 >= 1.0:
                        self._begin_commit()
                    else:
                        self.cancel()
                    return
                self._p = p0 + (p1 - p0) * fader_ease(k)
                self._apply_visual()
            elif self._manual:
                self._manual_step()
            else:
                self._p = min(1.0, now / max(1.0, self._duration_ms))
                self._apply_visual()
                if self._p >= 1.0:
                    self._begin_commit()
                    return
            self._last_tick_ms = now
        except Exception as e:
            print("[fader] tick:", e)
            # nunca deixar overlay/áudio presos por erro do motor
            try:
                self.cancel()
            except Exception as e:
                print("[fader failsafe cancel]", e)



# ============================================================
# COMPOSITOR PERMANENTE estilo vMix/OBS (v3.0.0)
# ------------------------------------------------------------
# Não existe "modo transição": os decks PGM (lado A) e PVW
# (lado B) renderizam via render API do libmpv (vo=libmpv +
# MpvRenderContext) para texturas OpenGL, e um shader mistura
# os dois lados com uniform t a cada vsync — sempre, não só na
# transição. FADE/DIP é só t indo de 0 a 1 pelo relógio; o
# fader manual é t seguindo a mão. Ao completar, os decks
# trocam de papel (sem reload, sem seek, sem overlay).
# TELÃO desenha a mesma textura composta (contextos GL
# compartilhados); o monitor PVW desenha a textura do lado B.
# Stills (imagem/PDF/slide/cronômetro) viram textura e misturam
# igual a vídeo. Qualquer falha → fallback total p/ v2.1.0.
# ============================================================

FADE_MIN_MS = 100
FADE_DEFAULT_MS = 500
FADE_MAX_MS = 1000


def sanitize_fade_ms(value, default=FADE_DEFAULT_MS):
    """Duração de FADE/DIP válida ou padrão (puro/testável).

    0, negativo, vazio ou lixo → padrão 500 ms (migração de config
    antiga que salvou a barra em zero). Valor válido é clampado
    p/ [100, 1000] ms — o mesmo intervalo que a UI mostra.
    """
    try:
        v = int(round(float(value)))
    except Exception:
        return int(default)
    if v <= 0:
        return int(default)
    return max(FADE_MIN_MS, min(FADE_MAX_MS, v))


def comp_canvas_size(widget_w, widget_h, dpr=1.0):
    """Tamanho do canvas 16:9 do compositor (texturas dos lados).

    Acompanha o quadro PGM em pixels físicos, com teto 1920x1080
    (telão 1080p não perde nada) e piso 640x360 (monitor pequeno
    não vira borrão se a janela crescer)."""
    try:
        w = int(max(1, float(widget_w or 0)) * max(1.0, float(dpr or 1.0)))
    except Exception:
        w = 1280
    w = max(640, min(1920, w))
    # largura par (codecs/texturas agradecem) e altura 16:9 par
    w -= w % 2
    h = int(round(w * 9.0 / 16.0))
    h -= h % 2
    return w, max(360, h)


def frame_interval_summary(intervals_ms, ideal_ms=16.7):
    """Resumo fotografável dos intervalos entre quadros apresentados.

    Puro/testável: devolve contagem, mín/média/máx, quantos passaram
    de 1,5x o intervalo ideal da tela (atrasados = engasgo visível)
    e um histograma simples em faixas do ideal.
    """
    vals = [float(v) for v in (intervals_ms or []) if v and float(v) > 0]
    ideal = float(ideal_ms or 16.7)
    if ideal <= 0:
        ideal = 16.7
    if not vals:
        return {"frames": 0, "min_ms": 0.0, "mean_ms": 0.0, "max_ms": 0.0,
                "late": 0, "ideal_ms": ideal,
                "hist": {"<=1x": 0, "1-1.5x": 0, "1.5-2.5x": 0, ">2.5x": 0}}
    hist = {"<=1x": 0, "1-1.5x": 0, "1.5-2.5x": 0, ">2.5x": 0}
    late = 0
    for v in vals:
        r = v / ideal
        if r <= 1.0:
            hist["<=1x"] += 1
        elif r <= 1.5:
            hist["1-1.5x"] += 1
        elif r <= 2.5:
            hist["1.5-2.5x"] += 1
        else:
            hist[">2.5x"] += 1
        if r > 1.5:
            late += 1
    return {"frames": len(vals), "min_ms": min(vals),
            "mean_ms": sum(vals) / len(vals), "max_ms": max(vals),
            "late": late, "ideal_ms": ideal, "hist": hist}


def format_interval_summary(summary):
    """Uma linha legível p/ painel/log a partir de frame_interval_summary."""
    if not summary or not summary.get("frames"):
        return "sem quadros medidos"
    h = summary.get("hist") or {}
    return (f"{summary['frames']} quadros · intervalo mín/média/máx "
            f"{summary['min_ms']:.1f}/{summary['mean_ms']:.1f}/"
            f"{summary['max_ms']:.1f} ms (ideal {summary['ideal_ms']:.1f}) · "
            f"atrasados {summary['late']} · hist "
            f"<=1x:{h.get('<=1x', 0)} 1-1.5x:{h.get('1-1.5x', 0)} "
            f"1.5-2.5x:{h.get('1.5-2.5x', 0)} >2.5x:{h.get('>2.5x', 0)}")


def first_frames_summary(intervals_ms, ideal_ms=16.7, count=10):
    """Intervalos dos primeiros quadros da transição (onde mora o
    sintoma 'engasga/perde a cor no começo'). Puro/testável."""
    vals = [round(float(v), 1) for v in (intervals_ms or [])
            if v and float(v) > 0][:int(count)]
    ideal = float(ideal_ms or 16.7)
    if ideal <= 0:
        ideal = 16.7
    late = sum(1 for v in vals if v > 1.5 * ideal)
    return {"first": vals, "first_late": late,
            "first_max_ms": max(vals) if vals else 0.0}


def mean_luminance_rgba(data):
    """Luminância média (0..1) de pixels RGBA8888 crus.

    Puro/testável. Usado pela sonda do DIAG (v3.2.2): amostra o
    FBO de cada lado e o composto p/ separar "mpv entrega preto"
    (lados ~0%) de "shader/apresentação mostra preto" (lados com
    imagem, composta/monitor preto). None se não há dado válido.
    """
    if not data:
        return None
    try:
        raw = bytes(data)
    except Exception:
        return None
    n = len(raw) // 4
    if n <= 0:
        return None
    total = 0.0
    for i in range(n):
        r = raw[i * 4]
        g = raw[i * 4 + 1]
        b = raw[i * 4 + 2]
        total += 0.2126 * r + 0.7152 * g + 0.0722 * b
    return total / (n * 255.0)


_GL_ERROR_NAMES = {
    0x0500: "GL_INVALID_ENUM", 0x0501: "GL_INVALID_VALUE",
    0x0502: "GL_INVALID_OPERATION", 0x0503: "GL_STACK_OVERFLOW",
    0x0504: "GL_STACK_UNDERFLOW", 0x0505: "GL_OUT_OF_MEMORY",
    0x0506: "GL_INVALID_FRAMEBUFFER_OPERATION",
    0x0507: "GL_CONTEXT_LOST",
}

_GL_FBO_STATUS_NAMES = {
    0x8CD5: "COMPLETE", 0x8CD6: "INCOMPLETE_ATTACHMENT",
    0x8CD7: "INCOMPLETE_MISSING_ATTACHMENT",
    0x8CDB: "INCOMPLETE_DRAW_BUFFER", 0x8CDC: "INCOMPLETE_READ_BUFFER",
    0x8CDD: "UNSUPPORTED", 0x8D56: "INCOMPLETE_MULTISAMPLE",
    0x8DA8: "INCOMPLETE_LAYER_TARGETS",
}


def gl_error_name(code):
    """Nome legível de um código glGetError (puro/testável)."""
    try:
        c = int(code or 0)
    except Exception:
        return f"GL erro {code!r}"
    if c == 0:
        return "GL_NO_ERROR"
    return _GL_ERROR_NAMES.get(c, f"GL erro 0x{c:04X}")


def gl_fbo_status_name(code):
    """Nome legível de glCheckFramebufferStatus (puro/testável)."""
    try:
        c = int(code or 0)
    except Exception:
        return f"FBO status {code!r}"
    return _GL_FBO_STATUS_NAMES.get(c, f"FBO status 0x{c:04X}")


class BlackWatchdog:
    """Rede anti-preto do compositor (pura/testável, v3.2.3/v3.2.4).

    Alimentada com luminâncias medidas (0..1 ou None) e estado
    dos decks. Dispara fallback quando, por sustain_ms contínuos
    fora de transição/FTB/still, a composta está ~preta
    (< threshold) E isso é impossível com imagem de verdade:
    - v3.2.4 (caso real do Alan): um lado TOCANDO tem imagem
      (> image_threshold) mas a composta sai preta — o passe de
      mistura está quebrado, mesmo com o outro deck pausado
      (na v3.2.3 o watchdog exigia os dois tocando e os dois
      lados pretos, então nunca disparou p/ ele); ou
    - v3.2.3: os dois decks tocando e os dois lados + composta
      ~pretos (mpv entregando preto).
    Vídeo legitimamente preto no PGM com PVW pausado/com imagem
    NÃO dispara: o lado que toca não tem imagem, a composta
    preta é o esperado. Medição faltando zera o relógio.
    """

    def __init__(self, threshold=0.01, sustain_ms=2500.0,
                 image_threshold=0.02):
        self.threshold = float(threshold)
        self.sustain_ms = float(sustain_ms)
        self.image_threshold = float(image_threshold)
        self._since_ms = None
        self.tripped = False

    def reset(self):
        self._since_ms = None
        self.tripped = False

    def feed(self, now_ms, lum_a, lum_b, lum_mix,
             playing_a, playing_b, blocked=False):
        """True = cair p/ o clássico agora (uma vez)."""
        if self.tripped:
            return False
        vals = (lum_a, lum_b, lum_mix)
        measured = all(v is not None for v in vals)
        mix_black = measured and float(lum_mix) < self.threshold
        # lado tocando com imagem, composta preta = mix quebrado
        mix_broken = mix_black and (
            (playing_a and float(lum_a) > self.image_threshold)
            or (playing_b and float(lum_b) > self.image_threshold))
        # mpv entregando preto nos dois lados tocando
        sides_black = (mix_black and playing_a and playing_b
                       and float(lum_a) < self.threshold
                       and float(lum_b) < self.threshold)
        black = not blocked and (mix_broken or sides_black)
        if not black:
            self._since_ms = None
            return False
        if self._since_ms is None:
            self._since_ms = float(now_ms)
            return False
        if float(now_ms) - self._since_ms >= self.sustain_ms:
            self.tripped = True
            return True
        return False


def format_first_frames(summary):
    if not summary or not summary.get("first"):
        return "primeiros quadros: sem medição"
    vals = "/".join(f"{v:.0f}" for v in summary["first"])
    return (f"primeiros {len(summary['first'])} intervalos (ms): {vals} · "
            f"atrasados no início {summary.get('first_late', 0)}")


class CompositorTransition:
    """Máquina de estados pura do t do compositor (testável).

    Estados: idle | armed | auto | manual | completing |
    returning. O relógio é injetado (ms monotônicos) — t nunca
    vem de contagem de frames, igual ao loop do OBS.
    v3.2.0: start_auto/release entram em "armed" com t congelado;
    o relógio só começa em mark_presented() — o primeiro quadro
    composto realmente apresentado (frameSwapped). Assim o custo
    de setup do clique (áudio, labels, primeiro render do PVW)
    não adianta o t nem rouba o começo do fade: o primeiro quadro
    que o olho vê é t=0 (ou o t da mão, no release manual).
    tick() devolve (t, evento) com evento em
    None | "completed" | "returned".
    """

    def __init__(self):
        self.state = "idle"
        self.t = 0.0
        self.mode = "FADE"
        self._duration_ms = 500.0
        self._t0 = 0.0        # início da animação atual
        self._from = 0.0      # t no início da animação
        self._to = 1.0        # destino da animação
        self._anim_ms = 500.0
        self._pending_state = None   # auto|completing|returning (armed)
        self.armed_at_ms = None

    @property
    def active(self):
        return self.state != "idle"

    def _clamp_dur(self, duration_ms):
        # FADE/DIP nunca 0: mínimo 100 ms em qualquer caminho
        try:
            v = float(duration_ms or 0)
        except Exception:
            return 500.0
        if v <= 0:
            return 500.0
        return max(100.0, min(5000.0, v))

    def start_auto(self, mode, duration_ms, now_ms):
        self.mode = str(mode or "FADE").upper()
        self._duration_ms = self._clamp_dur(duration_ms)
        self._from = self.t
        self._to = 1.0
        # duração proporcional ao que falta (pegar no meio não acelera)
        self._anim_ms = max(30.0, self._duration_ms * (1.0 - self.t))
        self._t0 = float(now_ms)
        self.armed_at_ms = float(now_ms)
        self._pending_state = "auto"
        self.state = "armed"

    def mark_presented(self, now_ms):
        """Primeiro quadro composto apresentado: relógio começa aqui."""
        if self.state != "armed":
            return False
        self._t0 = float(now_ms)
        self.state = self._pending_state or "auto"
        self._pending_state = None
        self.armed_at_ms = None
        return True

    @property
    def armed(self):
        return self.state == "armed"

    def start_manual(self, mode):
        self.mode = str(mode or "FADE").upper()
        self.state = "manual"

    def set_manual_t(self, t):
        if self.state == "manual":
            self.t = max(0.0, min(1.0, float(t)))
        return self.t

    def grab_manual(self):
        """Mão assume no meio do TAKE automático (t congela onde está)."""
        if self.state in ("armed", "auto", "completing", "returning"):
            self.state = "manual"
            self._pending_state = None
            self.armed_at_ms = None
        return self.t

    def release(self, now_ms, duration_ms=None):
        """Soltou o fader: ≥0,5 completa, <0,5 volta sem cortar."""
        if self.state != "manual":
            return self.state
        dur = self._clamp_dur(duration_ms or self._duration_ms)
        self._duration_ms = dur
        if self.t >= 0.5:
            self._from, self._to = self.t, 1.0
            self._anim_ms = max(30.0, dur * (1.0 - self.t))
            self._pending_state = "completing"
        else:
            self._from, self._to = self.t, 0.0
            self._anim_ms = max(30.0, dur * self.t)
            self._pending_state = "returning"
        self._t0 = float(now_ms)
        self.armed_at_ms = float(now_ms)
        self.state = "armed"
        return self.state

    def finish_now(self):
        """TAKE/CUT durante a transição: completa já no alvo."""
        if self.state == "idle":
            return None
        self.t = 1.0
        self.state = "idle"
        self._pending_state = None
        self.armed_at_ms = None
        return "completed"

    def cancel(self):
        """Cancela e volta ao PGM (t=0) sem trocar de papel."""
        was = self.state
        self.t = 0.0
        self.state = "idle"
        self._pending_state = None
        self.armed_at_ms = None
        return "returned" if was != "idle" else None

    def reset(self):
        self.t = 0.0
        self.state = "idle"
        self._pending_state = None
        self.armed_at_ms = None

    def tick(self, now_ms):
        if self.state == "armed":
            # t congelado até o primeiro quadro apresentado
            self.t = self._from
            return self.t, None
        if self.state in ("auto", "completing", "returning"):
            k = (float(now_ms) - self._t0) / max(1.0, self._anim_ms)
            if k >= 1.0:
                self.t = self._to
                done = self._to >= 1.0
                self.state = "idle"
                if done:
                    return self.t, "completed"
                self.t = 0.0
                return self.t, "returned"
            # alpha LINEAR no tempo (Fade do OBS): t anda uniforme
            self.t = self._from + (self._to - self._from) * max(0.0, k)
        return self.t, None


_COMP_VERTEX = """
attribute vec2 pos;
attribute vec2 uv;
varying vec2 v_uv;
void main() {
    v_uv = uv;
    gl_Position = vec4(pos, 0.0, 1.0);
}
"""

_COMP_FRAGMENT = """
#ifdef GL_ES
precision mediump float;
#endif
uniform sampler2D texA;
uniform sampler2D texB;
uniform float wA;
uniform float wB;
uniform float black;
uniform vec4 uvA;
uniform vec4 uvB;
uniform float flipA;
uniform float flipB;
varying vec2 v_uv;

vec4 sample_side(sampler2D tex, vec4 xf, float flip) {
    vec2 uv = (v_uv - xf.zw) / xf.xy;
    if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) {
        return vec4(0.0, 0.0, 0.0, 1.0);
    }
    uv.y = mix(uv.y, 1.0 - uv.y, flip);
    return texture2D(tex, uv);
}

void main() {
    vec3 c = sample_side(texA, uvA, flipA).rgb * wA
           + sample_side(texB, uvB, flipB).rgb * wB;
    gl_FragColor = vec4(c * (1.0 - black), 1.0);
}
"""


class _MixProgram:
    """Shader de mistura/blit compartilhado pelos widgets GL.

    Um único programa serve p/ misturar A+B (compositor), blitar
    a textura composta (telão) e mostrar um lado só (monitor PVW):
    basta zerar o peso do outro lado.
    """

    def __init__(self):
        self.program = None
        self.vao = None
        self.vbo = None
        self._loc = {}
        self._loc_pos = -1
        self._loc_uv = -1
        self.log = ""          # log do driver (compilação/link)
        self.missing_uniforms = []
        # último desenho (DIAG v3.2.4): prova do passe de mix —
        # pesos, texturas, viewport, locations e erro GL pós-draw
        self.last_draw = {}
        self.diag = "mix: nenhum desenho ainda"

    def ensure(self):
        if self.program is not None and self.program.isLinked():
            return True
        prog = QOpenGLShaderProgram()
        if not prog.addShaderFromSourceCode(QOpenGLShader.Vertex, _COMP_VERTEX):
            raise RuntimeError("vertex shader: " + prog.log())
        if not prog.addShaderFromSourceCode(QOpenGLShader.Fragment, _COMP_FRAGMENT):
            raise RuntimeError("fragment shader: " + prog.log())
        prog.bindAttributeLocation("pos", 0)
        prog.bindAttributeLocation("uv", 1)
        if not prog.link():
            raise RuntimeError("link shader: " + prog.log())
        # Log do driver mesmo com link OK (v3.2.3): aviso de
        # compilação pode explicar imagem preta sem erro fatal.
        try:
            self.log = (prog.log() or "").strip()
        except Exception:
            self.log = ""
        # Confere as locations REAIS pós-link (v3.2.2): se o driver
        # ignorar o bindAttributeLocation, habilitar 0/1 fixos pode
        # deixar o atributo pos sem dados → quad degenerado → tela
        # preta com render contando. Location -1 = erro visível.
        loc_pos = prog.attributeLocation("pos")
        loc_uv = prog.attributeLocation("uv")
        if loc_pos < 0 or loc_uv < 0:
            raise RuntimeError(
                f"atributos do shader sem location: pos={loc_pos} uv={loc_uv}")
        self._loc_pos = int(loc_pos)
        self._loc_uv = int(loc_uv)
        self.program = prog
        # quad tela cheia: pos xy + uv (v=0 embaixo, padrão GL)
        import array as _array
        verts = _array.array("f", [
            -1.0, -1.0, 0.0, 0.0,
             1.0, -1.0, 1.0, 0.0,
            -1.0,  1.0, 0.0, 1.0,
             1.0,  1.0, 1.0, 1.0,
        ])
        # v3.2.4: SEM VAO. O DIAG do Alan (Iris Xe, perfil de
        # compatibilidade) provou lados com imagem e composta
        # 0% — o passe de mix desenhava preto sem erro GL. O
        # estado capturado uma vez no VAO (atributos) é o elo
        # frágil: VAO não é compartilhável entre contextos,
        # o libmpv mexe no estado de atributos/VAO do contexto
        # entre um desenho e outro, e qualquer elo quebrado
        # vira quad degenerado silencioso. Agora cada draw()
        # re-especifica atributos+uniforms+estado do zero no
        # VAO padrão (perfil de compatibilidade tem VAO 0),
        # igual ao overlay do fader clássico, que sempre
        # funcionou. Custo: ~10 chamadas GL por quadro.
        self.vao = None
        self.vbo = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
        if not self.vbo.create():
            raise RuntimeError("VBO do quad de mistura não criou")
        self.vbo.bind()
        self.vbo.allocate(verts.tobytes(), len(verts) * 4)
        self.vbo.release()
        self._loc = {}
        self.prewarm_locations()
        return True

    def prewarm_locations(self):
        """Resolve os uniform locations já na inicialização (v3.2.0:
        nada de alocação/lookup preguiçoso no primeiro TAKE)."""
        if self.program is None:
            return
        for name in ("texA", "texB", "wA", "wB", "black",
                     "uvA", "uvB", "flipA", "flipB"):
            if self._u(name) < 0 and name not in self.missing_uniforms:
                self.missing_uniforms.append(name)

    def _u(self, name):
        loc = self._loc.get(name)
        if loc is None:
            loc = self.program.uniformLocation(name)
            self._loc[name] = loc
        return loc

    def draw(self, gl, tex_a, tex_b, w_a, w_b, uv_a, uv_b,
             flip_a, flip_b, black, width, height):
        """Desenha a mistura no FBO atualmente ligado.

        v3.2.4 — desenho à prova de estado herdado. Evidência do
        Alan: texturas dos lados com imagem (PGM 69% · PVW 46%),
        composta 0%, FBOs COMPLETE, sem erro GL nomeado. Entre
        um desenho e outro quem usa o contexto é o libmpv
        (render dos decks), que NÃO promete restaurar o estado
        GL — sampler object com filtro de mipmap ligado na unit
        (textura sem mipmaps amostra PRETO, silencioso), draw
        buffer em GL_NONE, alpha test/rasterizer discard/logic
        op, VAO/atributos trocados: tudo isso apaga o quad sem
        gerar erro. E o monitor PVW (contexto limpo, sem mpv)
        também preto aponta p/ o estado capturado no VAO.
        Correção: cada draw re-especifica TUDO — estado,
        samplers, parâmetros das texturas-fonte, uniforms
        (setUniformValue1i/1f explícitos) e atributos no VAO
        padrão — e registra o resultado em self.diag (DIAG).
        """
        self.ensure()
        prog = self.program
        vw = max(1, int(width))
        vh = max(1, int(height))

        def _try(fn, *args):
            try:
                fn(*args)
            except Exception:
                pass

        # --- estado limpo (nada herdado do libmpv/Qt) ---
        gl.glViewport(0, 0, vw, vh)
        for cap in (0x0BE2,   # GL_BLEND (mistura é no shader)
                    0x0C11,   # GL_SCISSOR_TEST
                    0x0B71,   # GL_DEPTH_TEST
                    0x0B90,   # GL_STENCIL_TEST
                    0x0B44,   # GL_CULL_FACE
                    0x0BC0,   # GL_ALPHA_TEST (compat)
                    0x8C89,   # GL_RASTERIZER_DISCARD
                    0x0BF2,   # GL_COLOR_LOGIC_OP (compat)
                    0x8DB9):  # GL_FRAMEBUFFER_SRGB
            _try(gl.glDisable, cap)
        for i in range(4):    # GL_CLIP_DISTANCE0..3
            _try(gl.glDisable, 0x3000 + i)
        _try(gl.glColorMask, True, True, True, True)
        _try(gl.glDepthMask, True)
        _try(gl.glStencilMask, 0xFF)
        _try(gl.glPolygonMode, 0x0408, 0x1B02)  # FRONT_AND_BACK, FILL
        # destino é sempre FBO (mix ou do widget): attachment 0.
        # Se o libmpv deixou draw buffer GL_NONE, o quad some
        # sem erro — religar explicitamente.
        if hasattr(gl, "glDrawBuffer"):
            _try(gl.glDrawBuffer, 0x8CE0)   # GL_COLOR_ATTACHMENT0
            _try(gl.glReadBuffer, 0x8CE0)
        # sampler objects herdados sobrescrevem os parâmetros da
        # textura: um com min-filter de mipmap torna a textura
        # do FBO (sem mipmaps) incompleta → amostra preto.
        if hasattr(gl, "glBindSampler"):
            _try(gl.glBindSampler, 0, 0)
            _try(gl.glBindSampler, 1, 0)
        # VAO padrão: atributos re-especificados abaixo, sem
        # depender de estado capturado (VAO não compartilha
        # entre contextos e o mpv troca o VAO do contexto).
        if hasattr(gl, "glBindVertexArray"):
            _try(gl.glBindVertexArray, 0)

        bound = prog.bind()
        # --- texturas-fonte + parâmetros (completa = não preta) ---
        for unit, tex in ((0x84C0, tex_a), (0x84C1, tex_b)):
            gl.glActiveTexture(unit)
            gl.glBindTexture(0x0DE1, int(tex or 0))  # GL_TEXTURE_2D
            if tex:
                _try(gl.glTexParameteri, 0x0DE1, 0x2801, 0x2601)
                _try(gl.glTexParameteri, 0x0DE1, 0x2800, 0x2601)
                _try(gl.glTexParameteri, 0x0DE1, 0x2802, 0x812F)
                _try(gl.glTexParameteri, 0x0DE1, 0x2803, 0x812F)
                _try(gl.glTexParameteri, 0x0DE1, 0x813C, 0)  # BASE_LEVEL
                _try(gl.glTexParameteri, 0x0DE1, 0x813D, 0)  # MAX_LEVEL
        # --- uniforms explícitos (1i/1f, sem ambiguidade) ---
        prog.setUniformValue1i(self._u("texA"), 0)
        prog.setUniformValue1i(self._u("texB"), 1)
        prog.setUniformValue1f(self._u("wA"), float(w_a))
        prog.setUniformValue1f(self._u("wB"), float(w_b))
        prog.setUniformValue1f(self._u("black"), float(black))
        prog.setUniformValue(self._u("uvA"), float(uv_a[0]),
                             float(uv_a[1]), float(uv_a[2]),
                             float(uv_a[3]))
        prog.setUniformValue(self._u("uvB"), float(uv_b[0]),
                             float(uv_b[1]), float(uv_b[2]),
                             float(uv_b[3]))
        prog.setUniformValue1f(self._u("flipA"), float(flip_a))
        prog.setUniformValue1f(self._u("flipB"), float(flip_b))
        # --- atributos re-especificados a cada desenho ---
        self.vbo.bind()
        prog.enableAttributeArray(self._loc_pos)
        prog.setAttributeBuffer(self._loc_pos, 0x1406, 0, 2, 16)
        prog.enableAttributeArray(self._loc_uv)
        prog.setAttributeBuffer(self._loc_uv, 0x1406, 8, 2, 16)
        gl.glDrawArrays(0x0005, 0, 4)  # GL_TRIANGLE_STRIP
        try:
            err = int(gl.glGetError() or 0)
        except Exception:
            err = -1
        prog.disableAttributeArray(self._loc_pos)
        prog.disableAttributeArray(self._loc_uv)
        self.vbo.release()
        gl.glActiveTexture(0x84C1)
        gl.glBindTexture(0x0DE1, 0)
        gl.glActiveTexture(0x84C0)
        gl.glBindTexture(0x0DE1, 0)
        prog.release()
        self.last_draw = {
            "bound": bool(bound), "linked": bool(prog.isLinked()),
            "program": int(prog.programId() or 0),
            "loc_pos": self._loc_pos, "loc_uv": self._loc_uv,
            "tex_a": int(tex_a or 0), "tex_b": int(tex_b or 0),
            "w_a": float(w_a), "w_b": float(w_b),
            "black": float(black), "viewport": (vw, vh),
            "gl_error": err,
            "uniforms": {n: self._loc.get(n) for n in
                         ("texA", "texB", "wA", "wB", "black",
                          "uvA", "uvB", "flipA", "flipB")},
        }
        d = self.last_draw
        self.diag = (
            f"mix: prog {d['program']} linked={d['linked']} "
            f"bind={d['bound']} attr pos={d['loc_pos']} "
            f"uv={d['loc_uv']} texA={d['tex_a']} texB={d['tex_b']} "
            f"wA={d['w_a']:.2f} wB={d['w_b']:.2f} "
            f"black={d['black']:.2f} viewport={vw}x{vh} "
            f"erro pós-draw={gl_error_name(err)}")

    def destroy(self):
        try:
            if self.vbo is not None:
                self.vbo.destroy()
        except Exception:
            pass
        try:
            if self.vao is not None:
                self.vao.destroy()
        except Exception:
            pass
        self.program = None
        self.vao = None
        self.vbo = None
        self._loc = {}
        self._loc_pos = -1
        self._loc_uv = -1
        self.missing_uniforms = []


if COMP_GL_OK:
    class CompositorWidget(QOpenGLWidget):
        """Program permanente: renderiza PGM+PVW (libmpv) e mistura.

        Ocupa a área do PGM. paintGL a cada vsync enquanto há
        vídeo tocando ou transição; parado, só redesenha quando o
        mpv avisa quadro novo (update_cb) ou o Studio pede.
        """

        progress = Signal(float)
        finished = Signal(bool)
        failed = Signal(str)
        presented = Signal()
        _mpv_frame = Signal()

        def __init__(self, studio, parent=None):
            super().__init__(parent)
            self.studio = studio
            self.setMinimumSize(320, 180)
            self.transition = CompositorTransition()
            self.black = 0.0
            self._decks = {"a": None, "b": None}
            self._stills = {"a": None, "b": None}       # (QImage, aspecto, stretch)
            self._still_pending = {"a": None, "b": None}
            self._still_tex = {"a": None, "b": None}
            self._render_ctx = {}   # id(deck) -> MpvRenderContext
            self._ctx_decks = {}    # id(deck) -> deck (mantém referência)
            # id(deck) -> CFUNCTYPE do get_proc_address. Precisa ficar
            # VIVO enquanto o render context existir: o libmpv guarda o
            # ponteiro C e chama de volta; se o GC coletar, crash.
            self._proc_fns = {}
            self._mix = _MixProgram()
            self._fbo = {"a": None, "b": None, "mix": None}
            self._canvas = (1280, 720)
            self._pending_canvas = None
            self._force_render = {"a": True, "b": True}
            self._gl_ready = False
            self._failed = False
            self._continuous = False
            self._last_t = -1.0
            self._clock = QElapsedTimer()
            self._clock.start()
            # instrumentação estilo Render Time do vMix
            self.stats = {"render_ms": 0.0, "presented": 0,
                          "missed": 0, "canvas": self._canvas}
            self._last_swap_ms = 0.0
            # diagnóstico v3.1.0: intervalos da última transição
            self._diag_capture = None      # lista de intervalos (ms)
            self._diag_meta = {}
            self.last_transition_diag = None
            self._swap_intervals = collections.deque(maxlen=600)
            # v3.2.0: os dois lados sempre quentes + diag do início
            self._paint_seq = 0
            self._side_render_count = {"a": 0, "b": 0}
            self._side_last_render_ms = {"a": None, "b": None}
            self._side_media_key = {"a": None, "b": None}
            self._diag_context = {}
            self._diag_last_swap_ms = None
            self._await_b_warm = False
            self._b_ready_to_start = True
            self._gl_info = ""
            # instrumentação GL (v3.2.3): nada de preto sem nome
            self.gl_errors = []        # ["etapa: GL_...", ...]
            self._gl_errors_seen = set()
            self.proc_missing = []     # getProcAddress -> NULL
            self.fbo_status = {}       # key -> "COMPLETE"/...
            self.probe_errors = {}     # key -> erro da sonda
            self.last_luminance = {}
            self.mix_selftest = "autoteste mix: não rodou"
            self.max_interval_ms = 0.0
            self.max_interval_at = ""
            self._mpv_frame.connect(self._on_mpv_frame, Qt.QueuedConnection)
            self.frameSwapped.connect(self._on_frame_swapped)
            # Meia taxa em repouso: mesmo com tudo pausado/still, o
            # compositor apresenta ~30x/s e re-renderiza o lado sem
            # quadro novo — caminho hwdec→GL nunca esfria e o TAKE
            # não paga alocação/upload no primeiro quadro.
            self._warm_timer = QTimer(self)
            self._warm_timer.setTimerType(Qt.PreciseTimer)
            self._warm_timer.setInterval(33)
            self._warm_timer.timeout.connect(self._on_warm_tick)

        # ---------- instrumentação GL (v3.2.3) ----------
        def _note_gl(self, msg):
            msg = str(msg)
            if msg in self._gl_errors_seen:
                return
            self._gl_errors_seen.add(msg)
            self.gl_errors.append(msg)
            del self.gl_errors[:-24]
            print("[compositor] GL:", msg)
            try:
                log = getattr(self.studio, "_comp_log", None)
                if log is not None:
                    log("GL " + msg)
            except Exception:
                pass

        def _check_gl_error(self, where):
            """glGetError nomeado por etapa; devolve o código."""
            try:
                gl = self.context().functions()
                code = int(gl.glGetError() or 0)
                # drena a fila p/ o próximo erro ser da etapa certa
                for _ in range(8):
                    if not code:
                        break
                    self._note_gl(f"{where}: {gl_error_name(code)}")
                    code = int(gl.glGetError() or 0)
                return code
            except Exception as e:
                self._note_gl(f"{where}: glGetError falhou: {e}")
                return -1

        # ---------- API p/ o Studio ----------
        def attach_decks(self, pgm_deck, pvw_deck):
            self._decks = {"a": pgm_deck, "b": pvw_deck}
            self._force_render = {"a": True, "b": True}
            self._side_media_key = {"a": None, "b": None}
            if self._gl_ready:
                self.makeCurrent()
                try:
                    self._ensure_render_contexts()
                except Exception as e:
                    self._fail(f"render context: {e}")
                finally:
                    self.doneCurrent()
            self.request_present()

        def swap_sides(self):
            """Troca de papéis ao completar: decks e stills trocam
            de lado; os render contexts seguem os decks."""
            self._decks["a"], self._decks["b"] = self._decks["b"], self._decks["a"]
            self._stills["a"], self._stills["b"] = self._stills["b"], self._stills["a"]
            self._still_pending["a"], self._still_pending["b"] = (
                self._still_pending["b"], self._still_pending["a"])
            self._still_tex["a"], self._still_tex["b"] = (
                self._still_tex["b"], self._still_tex["a"])
            self._force_render = {"a": True, "b": True}
            self._side_media_key["a"], self._side_media_key["b"] = (
                self._side_media_key["b"], self._side_media_key["a"])
            self._side_last_render_ms["a"], self._side_last_render_ms["b"] = (
                self._side_last_render_ms["b"], self._side_last_render_ms["a"])
            self.transition.reset()
            self._last_t = 0.0
            self.request_present()

        def note_media_changed(self, side):
            """Mídia do lado trocou: força render já (antes do TAKE)."""
            if side in self._force_render:
                self._force_render[side] = True
                self._side_media_key[side] = None
            self.request_present()

        def sync_media_keys(self):
            """Detecta troca de mídia nos decks (housekeeping 80 ms)
            e força o render do lado novo fora do caminho do TAKE."""
            changed = False
            for side in ("a", "b"):
                deck = self._decks.get(side)
                key = (id(deck), getattr(deck, "media_path", None)) \
                    if deck is not None else None
                if key != self._side_media_key.get(side):
                    self._side_media_key[side] = key
                    if key is not None and key[1]:
                        self._force_render[side] = True
                        changed = True
            if changed:
                self.request_present()
            return changed

        def side_warm(self, side, max_age_ms=250.0):
            """Lado renderizado há pouco (ou still já em textura)?"""
            if self._stills.get(side) is not None:
                return self._still_tex.get(side) is not None
            last = self._side_last_render_ms.get(side)
            if last is None:
                return False
            return (self._now_ms() - float(last)) <= float(max_age_ms)

        def side_render_age_ms(self, side):
            last = self._side_last_render_ms.get(side)
            if last is None:
                return None
            return int(self._now_ms() - float(last))

        def set_still(self, side, qimage, aspect=None, stretch=False):
            if qimage is None or qimage.isNull():
                self._stills[side] = None
                self._still_pending[side] = None
            else:
                img = qimage.convertToFormat(QImage.Format_RGBA8888)
                asp = aspect or (img.width() / max(1, img.height()))
                self._stills[side] = (img, float(asp), bool(stretch))
                self._still_pending[side] = self._stills[side]
                # v3.2.0: sobe p/ textura já no load, não no TAKE
                if self._gl_ready and not self._failed:
                    try:
                        self.makeCurrent()
                        self._upload_still(side)
                        self.doneCurrent()
                    except Exception as e:
                        print("[compositor] still upload:", e)
            self.request_present()

        def clear_still(self, side):
            self.set_still(side, None)

        def has_still(self, side):
            return self._stills.get(side) is not None

        def set_black(self, level):
            self.black = max(0.0, min(1.0, float(level)))
            self.request_present()

        def set_continuous(self, on):
            self._continuous = bool(on)
            if on:
                self.request_present()

        def request_present(self):
            if self.isVisible() and not self._failed:
                self.update()

        def _on_warm_tick(self):
            if self._failed or not self._gl_ready:
                return
            if self.transition.active or self._continuous:
                return  # vsync já manda nesses casos
            has_media = any(
                self._stills.get(side) is not None
                or getattr(self._decks.get(side), "media_path", None)
                for side in ("a", "b"))
            if has_media:
                self.request_present()

        def set_diag_context(self, ctx):
            self._diag_context = dict(ctx or {})

        # ---------- diagnóstico de pacing (v3.1.0) ----------
        def ideal_interval_ms(self):
            try:
                scr = self.screen()
                rate = float(scr.refreshRate()) if scr is not None else 0.0
                if 20.0 <= rate <= 360.0:
                    return 1000.0 / rate
            except Exception:
                pass
            return 1000.0 / 60.0

        def _diag_begin(self, mode, duration_ms, manual=False):
            self._diag_capture = []
            self._diag_last_swap_ms = None
            ctx = dict(getattr(self, "_diag_context", {}) or {})
            self._diag_meta = {
                "mode": str(mode or "FADE").upper(),
                "duration_ms": int(duration_ms or 0),
                "manual": bool(manual),
                "presented0": int(self.stats.get("presented") or 0),
                "missed0": int(self.stats.get("missed") or 0),
                "t0": self._now_ms(),
                "engine": "compositor",
                "pvw_warm": bool(self.side_warm("b")),
                "pvw_render_age_ms": self.side_render_age_ms("b"),
                "pgm_render_age_ms": self.side_render_age_ms("a"),
                "first_presented_ms": None,
                "b_wait_ms": None,
                "b_timeout": False,
            }
            self._diag_meta.update(ctx)

        def _diag_end(self, completed):
            cap, meta = self._diag_capture, self._diag_meta
            self._diag_capture = None
            if cap is None:
                return
            summary = frame_interval_summary(cap, self.ideal_interval_ms())
            summary.update(first_frames_summary(cap, self.ideal_interval_ms()))
            summary.update({
                "mode": meta.get("mode", "FADE"),
                "duration_ms": meta.get("duration_ms", 0),
                "manual": meta.get("manual", False),
                "completed": bool(completed),
                "wall_ms": int(self._now_ms() - float(meta.get("t0") or 0)),
                "presented": int(self.stats.get("presented") or 0)
                             - int(meta.get("presented0") or 0),
                "missed": int(self.stats.get("missed") or 0)
                          - int(meta.get("missed0") or 0),
                "render_ms": float(self.stats.get("render_ms") or 0.0),
                "canvas": tuple(self._canvas),
                "engine": meta.get("engine", "compositor"),
                "configured_ms": meta.get("configured_ms"),
                "displayed_ms": meta.get("displayed_ms"),
                "pvw_warm": meta.get("pvw_warm"),
                "pvw_render_age_ms": meta.get("pvw_render_age_ms"),
                "pgm_render_age_ms": meta.get("pgm_render_age_ms"),
                "pvw_seek_age_ms": meta.get("pvw_seek_age_ms"),
                "first_presented_ms": meta.get("first_presented_ms"),
                "b_wait_ms": meta.get("b_wait_ms"),
                "b_timeout": meta.get("b_timeout", False),
            })
            self.last_transition_diag = summary

        # ---------- transição ----------
        def _now_ms(self):
            return float(self._clock.elapsed())

        def _arm_watchdog(self):
            # Se nenhum quadro for apresentado (widget oculto/GL
            # travado), o relógio começa mesmo assim após 750 ms —
            # nunca deixar a transição armada para sempre.
            def _fire():
                if self.transition.armed:
                    self._diag_meta["b_timeout"] = True
                    self.transition.mark_presented(self._now_ms())
                    self.request_present()
            QTimer.singleShot(750, _fire)

        def start_auto(self, mode, duration_ms):
            self._diag_begin(mode, duration_ms, manual=False)
            # Primeiro paint (t=0, relógio armado) re-renderiza os
            # dois lados: se o PVW estava frio/preto, o custo cai
            # ANTES de o fade andar — nada de misturar p/ preto
            # (vídeo que sai perdendo a cor).
            self._force_render = {"a": True, "b": True}
            self._await_b_warm = not self.side_warm("b")
            self._b_ready_to_start = not self._await_b_warm
            self.transition.start_auto(mode, duration_ms, self._now_ms())
            self._arm_watchdog()
            self.request_present()

        def start_manual(self, mode, duration_ms=0):
            if self._diag_capture is None:
                self._diag_begin(mode, duration_ms, manual=True)
            self._force_render = {"a": True, "b": True}
            self.transition.start_manual(mode)
            self.request_present()

        def set_manual_t(self, t):
            self.transition.set_manual_t(t)
            self._emit_progress(self.transition.t)
            self.request_present()

        def grab_manual(self):
            self.transition.grab_manual()
            self.request_present()

        def release_manual(self, duration_ms):
            self.transition.release(self._now_ms(), duration_ms)
            self._await_b_warm = False
            self._b_ready_to_start = True
            self._arm_watchdog()
            self.request_present()

        def finish_now(self):
            self._await_b_warm = False
            ev = self.transition.finish_now()
            self._diag_end(ev == "completed")
            if ev == "completed":
                self._emit_progress(1.0)
                QTimer.singleShot(0, lambda: self.finished.emit(True))
            self.request_present()

        def cancel_transition(self):
            self._await_b_warm = False
            ev = self.transition.cancel()
            self._diag_end(False)
            self._emit_progress(0.0)
            if ev == "returned":
                QTimer.singleShot(0, lambda: self.finished.emit(False))
            self.request_present()

        def _emit_progress(self, t):
            if abs(t - self._last_t) >= 0.001 or t in (0.0, 1.0):
                self._last_t = t
                self.progress.emit(float(t))

        # ---------- texturas p/ PVW/TELÃO ----------
        def mix_texture(self):
            fbo = self._fbo.get("mix")
            return int(fbo.texture()) if fbo is not None else 0

        def side_texture(self, side):
            if self._stills.get(side) is not None:
                tex = self._still_tex.get(side)
                return int(tex.textureId()) if tex is not None else 0
            fbo = self._fbo.get(side)
            return int(fbo.texture()) if fbo is not None else 0

        def probe_luminance(self):
            """Luminância média amostral dos FBOs (DIAG).

            v3.2.4: toImage() é o caminho principal e único. O
            glReadPixels do PySide6 rejeita o endereço ctypes
            como int ("wrong argument values") — na v3.2.3 cada
            medição caía p/ toImage (que funcionou e provou
            lados com imagem/composta preta), mas o erro repetido
            com endereços diferentes inundava o DIAG e expulsava
            os erros GL de verdade da lista. Agora: sem
            glReadPixels, sem spam; probe_errors só em falha
            real de medição e nunca vai p/ gl_errors.
            Devolve {"a": float|None, "b": ..., "mix": ...}.
            """
            out = {"a": None, "b": None, "mix": None}
            self.probe_errors = {}
            if not self._gl_ready or self._failed:
                self.probe_errors["geral"] = (
                    f"GL não pronto (ready={self._gl_ready} "
                    f"failed={self._failed})")
                return out
            # still: mede da imagem (o FBO do lado não é a fonte)
            for side in ("a", "b"):
                still = self._stills.get(side)
                if still is not None:
                    try:
                        img = still[0]
                        cw = max(1, min(48, img.width()))
                        ch = max(1, min(27, img.height()))
                        crop = img.copy((img.width() - cw) // 2,
                                        (img.height() - ch) // 2, cw, ch)
                        crop = crop.convertToFormat(
                            QImage.Format_RGBA8888)
                        out[side] = mean_luminance_rgba(
                            bytes(crop.constBits()))
                    except Exception as e:
                        self.probe_errors[side] = f"still: {e}"
            try:
                self.makeCurrent()
            except Exception as e:
                self.probe_errors["geral"] = f"makeCurrent: {e}"
                return out
            try:
                cw, ch = self._canvas
                w = max(1, min(48, cw))
                h = max(1, min(27, ch))
                for key in ("a", "b", "mix"):
                    if out.get(key) is not None:
                        continue          # still já medido
                    fbo = self._fbo.get(key)
                    if fbo is None:
                        self.probe_errors[key] = "FBO inexistente"
                        continue
                    try:
                        img = fbo.toImage()
                        if img is None or img.isNull():
                            raise RuntimeError("toImage nulo")
                        img = img.convertToFormat(
                            QImage.Format_RGBA8888)
                        crop = img.copy(
                            max(0, (img.width() - w) // 2),
                            max(0, (img.height() - h) // 2), w, h)
                        out[key] = mean_luminance_rgba(
                            bytes(crop.constBits()))
                        if out[key] is None:
                            self.probe_errors[key] = "leitura vazia"
                    except Exception as e:
                        self.probe_errors[key] = f"toImage: {e}"
            except Exception as e:
                self.probe_errors["geral"] = f"{type(e).__name__}: {e}"
            finally:
                try:
                    self.doneCurrent()
                except Exception:
                    pass
            self.last_luminance = dict(out)
            return out

        def side_uv(self, side):
            """(uv_transform, flip) do lado, p/ desenhar fora daqui."""
            still = self._stills.get(side)
            if still is not None:
                _img, asp, stretch = still
                return fader_letterbox_uv(asp, 16.0 / 9.0, stretch), 1.0
            return (1.0, 1.0, 0.0, 0.0), 0.0

        # ---------- GL ----------
        def _mix_selftest(self):
            """Prova do passe de mistura com cores conhecidas (v3.2.4).

            Limpa A=vermelho, B=verde, mistura wA=1 e wB=1 p/ o
            FBO mix e mede a luminância. Se o autoteste passa
            mas a composta real fica preta, o culpado é estado
            herdado do libmpv entre desenhos; se falha, é o
            próprio draw/shader/atributos nesta GPU. Resultado
            vai p/ o DIAG (self.mix_selftest). Os renders reais
            dos decks sobrescrevem A/B/mix no primeiro paint.
            """
            try:
                try:
                    gl = self.context().extraFunctions()
                except Exception:
                    gl = self.context().functions()
                cw, ch = self._canvas
                for key, col in (("a", (1.0, 0.0, 0.0)),
                                 ("b", (0.0, 1.0, 0.0)),
                                 ("mix", (0.0, 0.0, 0.0))):
                    fbo = self._fbo.get(key)
                    if fbo is None or not fbo.bind():
                        raise RuntimeError(f"FBO {key} não ligou")
                    gl.glViewport(0, 0, cw, ch)
                    gl.glClearColor(col[0], col[1], col[2], 1.0)
                    gl.glClear(0x4000)
                    fbo.release()
                vals = {}
                for label, w_a, w_b in (("wA=1", 1.0, 0.0),
                                        ("wB=1", 0.0, 1.0)):
                    mix_fbo = self._fbo["mix"]
                    mix_fbo.bind()
                    self._mix.draw(
                        gl, int(self._fbo["a"].texture()),
                        int(self._fbo["b"].texture()), w_a, w_b,
                        (1.0, 1.0, 0.0, 0.0), (1.0, 1.0, 0.0, 0.0),
                        0.0, 0.0, 0.0, cw, ch)
                    mix_fbo.release()
                    img = mix_fbo.toImage().convertToFormat(
                        QImage.Format_RGBA8888)
                    vals[label] = mean_luminance_rgba(
                        bytes(img.constBits()))
                ok = all(v is not None and v > 0.05
                         for v in vals.values())
                txt = " · ".join(
                    f"{k} luminância "
                    f"{'?' if v is None else format(v * 100, '.0f') + '%'}"
                    for k, v in vals.items())
                self.mix_selftest = (
                    f"autoteste mix: {'OK' if ok else 'FALHOU'} ({txt})")
                if not ok:
                    self._note_gl(self.mix_selftest
                                  + " · " + self._mix.diag)
                self._force_render = {"a": True, "b": True}
            except Exception as e:
                self.mix_selftest = f"autoteste mix: erro {e}"
                self._note_gl(self.mix_selftest)

        def initializeGL(self):
            try:
                ctx = self.context()
                if ctx is None or not ctx.isValid():
                    raise RuntimeError("contexto OpenGL inválido")
                try:
                    ctx.aboutToBeDestroyed.connect(self._on_context_destroyed)
                except Exception:
                    pass
                self._mix.ensure()          # shader+VBO+uniforms
                self._make_fbos(self._canvas)   # FBOs A/B/mix
                self._mix_selftest()        # prova do passe de mix
                self._ensure_render_contexts()  # contextos dos 2 decks
                for side in ("a", "b"):     # stills pendentes já sobem
                    self._upload_still(side)
                self._gl_ready = True
                self._failed = False
                self._force_render = {"a": True, "b": True}
                try:
                    self._warm_timer.setInterval(
                        max(16, int(round(self.ideal_interval_ms() * 2))))
                    self._warm_timer.start()
                except Exception:
                    pass
                self._check_gl_error("initializeGL")
                if getattr(self._mix, "log", ""):
                    self._note_gl(f"shader log: {self._mix.log[:300]}")
                if getattr(self._mix, "missing_uniforms", None):
                    self._note_gl("uniforms sem location: "
                                  + ",".join(self._mix.missing_uniforms))
                try:
                    gl = ctx.functions()
                    ver = gl.glGetString(0x1F02)   # GL_VERSION
                    ren = gl.glGetString(0x1F01)   # GL_RENDERER
                    prof = ""
                    try:
                        fmt = ctx.format()
                        prof = (f" · perfil {fmt.profile()} "
                                f"{fmt.majorVersion()}."
                                f"{fmt.minorVersion()}")
                    except Exception:
                        pass
                    self._gl_info = f"GL {ver} · {ren}{prof}"
                    print(f"[compositor] {self._gl_info} · "
                          f"canvas {self._canvas[0]}x{self._canvas[1]}")
                except Exception:
                    print("[compositor] GL pronto")
                self.request_present()
            except Exception as e:
                self._fail(f"initializeGL: {e}")

        def resizeGL(self, w, h):
            try:
                dpr = float(self.devicePixelRatioF() or 1.0)
            except Exception:
                dpr = 1.0
            size = comp_canvas_size(w, h, dpr)
            if abs(size[0] - self._canvas[0]) >= 64:
                self._pending_canvas = size

        def _make_fbos(self, size):
            fmt = QOpenGLFramebufferObjectFormat()
            fmt.setInternalTextureFormat(0x8058)  # GL_RGBA8
            fmt.setAttachment(QOpenGLFramebufferObject.NoAttachment)
            fmt.setTextureTarget(0x0DE1)          # GL_TEXTURE_2D
            try:
                fmt.setMipmap(False)
                fmt.setSamples(0)
            except Exception:
                pass
            for key in ("a", "b", "mix"):
                old = self._fbo.get(key)
                self._fbo[key] = QOpenGLFramebufferObject(size[0], size[1], fmt)
                if old is not None:
                    del old
                # Filtros explícitos (v3.2.2): textura de FBO com
                # min filter de mipmap sem mipmaps gerados é
                # "incompleta" e amostra PRETO no shader — tela
                # preta com render contando. LINEAR + clamp sempre,
                # sem depender do default do Qt/driver.
                try:
                    gl = self.context().functions()
                    gl.glBindTexture(0x0DE1, int(self._fbo[key].texture()))
                    gl.glTexParameteri(0x0DE1, 0x2801, 0x2601)  # MIN=LINEAR
                    gl.glTexParameteri(0x0DE1, 0x2800, 0x2601)  # MAG=LINEAR
                    gl.glTexParameteri(0x0DE1, 0x2802, 0x812F)  # WRAP_S=CLAMP
                    gl.glTexParameteri(0x0DE1, 0x2803, 0x812F)  # WRAP_T=CLAMP
                    gl.glBindTexture(0x0DE1, 0)
                except Exception as e:
                    self._note_gl(f"filtros FBO {key}: {e}")
                # FBO completo? Incompleto = libmpv desenha no
                # vazio e a tela fica preta sem erro visível.
                try:
                    fbo = self._fbo[key]
                    gl = self.context().functions()
                    if not fbo.isValid():
                        self.fbo_status[key] = "INVÁLIDO"
                        self._note_gl(f"FBO {key} inválido")
                    elif fbo.bind():
                        status = int(gl.glCheckFramebufferStatus(0x8D40))
                        self.fbo_status[key] = gl_fbo_status_name(status)
                        if status != 0x8CD5:  # GL_FRAMEBUFFER_COMPLETE
                            self._note_gl(
                                f"FBO {key}: {self.fbo_status[key]}")
                        fbo.release()
                    else:
                        self.fbo_status[key] = "bind falhou"
                        self._note_gl(f"FBO {key}: bind falhou")
                except Exception as e:
                    self.fbo_status[key] = f"erro: {e}"
                    self._note_gl(f"FBO {key} status: {e}")
            self._check_gl_error("make_fbos")
            self._canvas = size
            self.stats["canvas"] = size
            self._force_render = {"a": True, "b": True}

        def _ensure_render_contexts(self):
            for side in ("a", "b"):
                deck = self._decks.get(side)
                if deck is None or getattr(deck, "player", None) is None:
                    continue
                if id(deck) in self._render_ctx:
                    continue
                self._create_render_ctx(deck)

        def _create_render_ctx(self, deck):
            if not MPV_OK or mpv is None:
                raise RuntimeError("libmpv indisponível")
            glctx = self.context()

            def _get_proc_address(_ctx, name):
                try:
                    if isinstance(name, bytes):
                        name = name.decode("utf-8", "ignore")
                    addr = int(glctx.getProcAddress(name) or 0)
                    if not addr and name not in self.proc_missing:
                        # v3.2.4: informativo, não erro. O libmpv
                        # sonda funções opcionais (glGetnTexImage,
                        # glGetnUniformdv, glMultiDrawArraysIndirect
                        # Count...) que o Qt não expõe; ele segue sem
                        # elas — os lados renderizam imagem, prova
                        # no DIAG. Fica na lista do DIAG, sem poluir
                        # gl_errors nem o compositor.log.
                        self.proc_missing.append(str(name))
                        del self.proc_missing[:-40]
                    return addr
                except Exception as e:
                    self._note_gl(f"getProcAddress {name!r}: {e}")
                    return 0

            # O campo get_proc_address da struct MpvOpenGLInitParams é
            # do tipo CFUNCTYPE (mpv.MpvGlGetProcAddressFn): passar a
            # função Python pura gera "TypeError: expected
            # CFunctionType instance, got function" — foi isso que
            # impediu o compositor de ligar (v3.2.0, DIAG do Alan).
            # Envolver no tipo e manter a referência viva no dict.
            proc_fn = mpv.MpvGlGetProcAddressFn(_get_proc_address)
            self._proc_fns[id(deck)] = proc_fn
            ctx = mpv.MpvRenderContext(
                deck.player, "opengl",
                opengl_init_params={"get_proc_address": proc_fn},
            )
            # Callback vem de thread do mpv: só emite sinal queued.
            # (O python-mpv envolve o update_cb no RenderUpdateFn
            # dele e mantém a referência no próprio contexto.)
            ctx.update_cb = lambda: self._mpv_frame.emit()
            self._render_ctx[id(deck)] = ctx
            self._ctx_decks[id(deck)] = deck
            print(f"[compositor] render context criado ({deck.name})")

        def _free_render_contexts(self):
            for deck_id, ctx in list(self._render_ctx.items()):
                try:
                    ctx.update_cb = None
                except Exception:
                    pass
                try:
                    ctx.free()
                except Exception as e:
                    print("[compositor] free render ctx:", e)
            self._render_ctx = {}
            self._ctx_decks = {}
            # Só depois do free() de todos: o libmpv não chama mais
            # o get_proc_address, então o CFUNCTYPE pode morrer.
            self._proc_fns = {}

        def _on_context_destroyed(self):
            # Contexto Qt morrendo: libera os render contexts do mpv
            # com ele ainda corrente; FBOs/texturas morrem junto.
            try:
                self.makeCurrent()
                self._free_render_contexts()
                self._mix.destroy()
                self.doneCurrent()
            except Exception as e:
                print("[compositor] context destroyed:", e)
            self._fbo = {"a": None, "b": None, "mix": None}
            self._still_tex = {"a": None, "b": None}
            self._still_pending = dict(self._stills)
            self._side_last_render_ms = {"a": None, "b": None}
            self._gl_ready = False
            try:
                self._warm_timer.stop()
            except Exception:
                pass

        def shutdown(self):
            try:
                if self.context() is not None and self.context().isValid():
                    self.makeCurrent()
                    self._free_render_contexts()
                    self._mix.destroy()
                    for side in ("a", "b"):
                        tex = self._still_tex.get(side)
                        if tex is not None:
                            tex.destroy()
                    self.doneCurrent()
            except Exception as e:
                print("[compositor] shutdown:", e)
            self._gl_ready = False
            try:
                self._warm_timer.stop()
            except Exception:
                pass

        def _fail(self, msg):
            if self._failed:
                return
            self._failed = True
            self._gl_ready = False
            try:
                self._warm_timer.stop()
            except Exception:
                pass
            print("[compositor] FALHA:", msg)
            QTimer.singleShot(0, lambda m=str(msg): self.failed.emit(m))

        def _on_mpv_frame(self):
            self.request_present()

        def _on_frame_swapped(self):
            now = float(self._clock.elapsed())
            if self._last_swap_ms:
                interval = now - self._last_swap_ms
                if interval > self.max_interval_ms and \
                        (self._continuous or self.transition.active):
                    self.max_interval_ms = float(interval)
                    try:
                        import datetime as _dt
                        self.max_interval_at = _dt.datetime.now(
                        ).strftime("%H:%M:%S")
                    except Exception:
                        self.max_interval_at = ""
                if self._continuous or self.transition.active:
                    self._swap_intervals.append(interval)
                    # swap perdido: intervalo >> 1 frame da tela
                    if interval > 1.5 * self.ideal_interval_ms():
                        self.stats["missed"] += 1
            # Intervalos da transição: só entre quadros DELA. O
            # intervalo desde o último quadro de repouso (antes do
            # clique) não é engasgo do fade e poluía o diagnóstico.
            if self._diag_capture is not None:
                if self._diag_last_swap_ms is not None:
                    self._diag_capture.append(now - self._diag_last_swap_ms)
                self._diag_last_swap_ms = now
            self._last_swap_ms = now
            for ctx in list(self._render_ctx.values()):
                try:
                    ctx.report_swap()
                except Exception:
                    pass
            # v3.2.0: relógio do fade começa no 1º quadro composto
            # apresentado com o PVW quente (t=0 já foi à tela).
            if self.transition.armed and self._b_ready_to_start:
                if self._diag_capture is not None:
                    t0 = float(self._diag_meta.get("t0") or now)
                    if self._diag_meta.get("first_presented_ms") is None:
                        self._diag_meta["first_presented_ms"] = int(now - t0)
                    if self._await_b_warm:
                        self._diag_meta["b_wait_ms"] = int(now - t0)
                self._await_b_warm = False
                self.transition.mark_presented(now)
            if self._continuous or self.transition.active:
                self.update()

        def _upload_still(self, side):
            pending = self._still_pending.get(side)
            if pending is None:
                return
            self._still_pending[side] = None
            img = pending[0]
            old = self._still_tex.get(side)
            tex = QOpenGLTexture(img)
            tex.setMinificationFilter(QOpenGLTexture.Linear)
            tex.setMagnificationFilter(QOpenGLTexture.Linear)
            tex.setWrapMode(QOpenGLTexture.ClampToEdge)
            self._still_tex[side] = tex
            if old is not None:
                old.destroy()

        def _render_side(self, side, warm_force=False):
            """Renderiza o deck do lado p/ seu FBO.

            Quadro novo do mpv → renderiza. Sem quadro novo, só
            re-renderiza se forçado (load/troca/TAKE) ou no tick de
            aquecimento em repouso (meia taxa): o caminho
            hwdec→GL nunca esfria, sem custo de render cheio parado.
            Devolve True se renderizou neste paint.
            """
            deck = self._decks.get(side)
            if deck is None or getattr(deck, "player", None) is None:
                return False
            ctx = self._render_ctx.get(id(deck))
            if ctx is None:
                self._create_render_ctx(deck)
                ctx = self._render_ctx.get(id(deck))
                if ctx is None:
                    return False
            fbo = self._fbo.get(side)
            if fbo is None:
                return False
            try:
                has_frame = bool(ctx.update())
            except Exception:
                has_frame = True
            if not has_frame and not self._force_render.get(side) \
                    and not warm_force:
                return False
            self._force_render[side] = False
            ctx.render(
                opengl_fbo={
                    "fbo": int(fbo.handle()),
                    "w": int(self._canvas[0]),
                    "h": int(self._canvas[1]),
                    "internal_format": 0x8058,  # GL_RGBA8
                },
                flip_y=True,
                block_for_target_time=False,
            )
            self._side_render_count[side] = \
                int(self._side_render_count.get(side) or 0) + 1
            if self._side_render_count[side] <= 3 or \
                    self._side_render_count[side] % 300 == 0:
                self._check_gl_error(f"render libmpv lado {side}")
            self._side_last_render_ms[side] = self._now_ms()
            return True

        def paintGL(self):
            if self._failed:
                return
            t_start = time.perf_counter()
            try:
                self._paint()
            except Exception as e:
                self._fail(f"paintGL: {e}")
                return
            ms = (time.perf_counter() - t_start) * 1000.0
            prev = float(self.stats.get("render_ms") or 0.0)
            self.stats["render_ms"] = ms if prev <= 0 else prev * 0.9 + ms * 0.1
            self.stats["presented"] = int(self.stats.get("presented") or 0) + 1
            self.presented.emit()

        def _paint(self):
            # extraFunctions: superset c/ glDrawBuffer/glBindSampler/
            # glBindVertexArray p/ o reset de estado do mix (v3.2.4)
            try:
                gl = self.context().extraFunctions()
            except Exception:
                gl = self.context().functions()
            if self._pending_canvas is not None:
                self._make_fbos(self._pending_canvas)
                self._pending_canvas = None
                # stills precisam re-upload? Não: textura é própria.
            self._paint_seq += 1
            # t do relógio/fader — nunca de contagem de frames.
            # Progresso (áudio/UI do Studio) só DEPOIS de desenhar:
            # nada de trabalho de GUI/mpv antes do quadro sair.
            t, event = self.transition.tick(self._now_ms())
            # Em repouso, lado sem quadro novo re-renderiza em meia
            # taxa (paint sim, paint não) p/ nunca esfriar.
            warm_tick = (not self.transition.active
                         and self._paint_seq % 2 == 0)
            rendered = {}
            for side in ("a", "b"):
                self._upload_still(side)
                if self._stills.get(side) is None:
                    rendered[side] = self._render_side(
                        side, warm_force=warm_tick)
                else:
                    rendered[side] = self._still_tex.get(side) is not None
            if self._await_b_warm and rendered.get("b"):
                # PVW renderizou neste quadro t=0: ao apresentar,
                # o relógio pode começar (frameSwapped).
                self._b_ready_to_start = True
            w_a, w_b, _alpha = fader_weights(self.transition.mode, t)
            uv_a, flip_a = self.side_uv("a")
            uv_b, flip_b = self.side_uv("b")
            # mistura p/ a textura composta (telão desenha esta)
            mix_fbo = self._fbo.get("mix")
            if mix_fbo is not None:
                mix_fbo.bind()
                self._mix.draw(
                    gl, self.side_texture("a"), self.side_texture("b"),
                    w_a, w_b, uv_a, uv_b, flip_a, flip_b, self.black,
                    self._canvas[0], self._canvas[1],
                )
                mix_fbo.release()
            # Apresenta a composta no widget do PGM. ATENÇÃO: o
            # QOpenGLWidget exibe o FBO PRÓPRIO dele, não o
            # framebuffer 0 — mix_fbo.release() liga o 0 e o desenho
            # de apresentação se perdia (monitor PGM preto com o
            # compositor renderizando saudável, DIAG do Alan na
            # v3.2.1). Religar o defaultFramebufferObject do widget.
            gl.glBindFramebuffer(0x8D40,  # GL_FRAMEBUFFER
                                 int(self.defaultFramebufferObject()))
            gl.glClearColor(0.0, 0.0, 0.0, 1.0)
            gl.glClear(0x4000)  # GL_COLOR_BUFFER_BIT
            dpr = float(self.devicePixelRatioF() or 1.0)
            vw = max(1, int(self.width() * dpr))
            vh = max(1, int(self.height() * dpr))
            self._mix.draw(
                gl, self.mix_texture(), 0, 1.0, 0.0,
                (1.0, 1.0, 0.0, 0.0), (1.0, 1.0, 0.0, 0.0),
                0.0, 0.0, 0.0, vw, vh,
            )
            if self._paint_seq <= 5 or self._paint_seq % 120 == 0:
                self._check_gl_error("paint (mistura+apresentação)")
            self._emit_progress(t)
            if event == "completed":
                self._diag_end(True)
                QTimer.singleShot(0, lambda: self.finished.emit(True))
            elif event == "returned":
                self._diag_end(False)
                QTimer.singleShot(0, lambda: self.finished.emit(False))

    class CompTextureWidget(QOpenGLWidget):
        """Desenha uma textura do compositor (mix no telão, lado B
        no monitor PVW) com contextos compartilhados."""

        def __init__(self, compositor, source, parent=None):
            super().__init__(parent)
            self._comp = compositor
            self._source = source  # "mix" | "b"
            self.stretch = False
            self._mix = _MixProgram()
            self.setMinimumSize(160, 90)
            try:
                compositor.presented.connect(
                    self._on_presented, Qt.QueuedConnection)
            except Exception:
                pass

        def _on_presented(self):
            if self.isVisible():
                self.update()

        def initializeGL(self):
            try:
                ctx = self.context()
                if ctx is not None:
                    # Contexto recriado (monitor/DPI): programa/VAO
                    # antigos morrem com ele — sem isso o draw usa
                    # objetos mortos e o monitor fica preto.
                    ctx.aboutToBeDestroyed.connect(self._on_ctx_destroyed)
                self._mix.ensure()   # inclui uniforms pré-resolvidos
            except Exception as e:
                print("[compositor] textura initializeGL:", e)

        def _on_ctx_destroyed(self):
            try:
                self.makeCurrent()
                self._mix.destroy()
                self.doneCurrent()
            except Exception:
                self._mix.destroy()

        def paintGL(self):
            try:
                try:
                    gl = self.context().extraFunctions()
                except Exception:
                    gl = self.context().functions()
                # Desenha no FBO do próprio widget (nunca no 0):
                # mesmo cuidado do CompositorWidget (v3.2.2).
                gl.glBindFramebuffer(
                    0x8D40, int(self.defaultFramebufferObject()))
                gl.glClearColor(0.0, 0.0, 0.0, 1.0)
                gl.glClear(0x4000)  # GL_COLOR_BUFFER_BIT
                dpr = float(self.devicePixelRatioF() or 1.0)
                vw = max(1, int(self.width() * dpr))
                vh = max(1, int(self.height() * dpr))
                if self._source == "mix":
                    tex = self._comp.mix_texture()
                    uv, flip = (1.0, 1.0, 0.0, 0.0), 0.0
                    # canvas é 16:9: fit na tela ou stretch (formato)
                    uv = fader_letterbox_uv(16.0 / 9.0, vw / max(1, vh),
                                            self.stretch)
                else:
                    tex = self._comp.side_texture("b")
                    uv, flip = self._comp.side_uv("b")
                if not tex:
                    gl.glViewport(0, 0, vw, vh)
                    gl.glClearColor(0.0, 0.0, 0.0, 1.0)
                    gl.glClear(0x4000)  # GL_COLOR_BUFFER_BIT
                    return
                self._mix.draw(gl, tex, 0, 1.0, 0.0, uv,
                               (1.0, 1.0, 0.0, 0.0), flip, 0.0, 0.0,
                               vw, vh)
            except Exception as e:
                print("[compositor] textura paintGL:", e)
                try:
                    self._comp._note_gl(
                        f"textura {self._source} paintGL: {e}")
                except Exception:
                    pass

        def shutdown(self):
            try:
                if self.context() is not None and self.context().isValid():
                    self.makeCurrent()
                    self._mix.destroy()
                    self.doneCurrent()
            except Exception:
                pass


class StudioWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"A Media Presenter {APP_VERSION}")
        self.resize(1680, 920)
        self.setMinimumSize(760, 480)  # Studio responsivo para notebooks/telas menores
        self.setAcceptDrops(True)

        self.pvw_path = None
        self.pgm_path = None
        self.pvw_kind = None
        self.pgm_kind = None
        self.auto_next = True
        self.loop_current = False
        self.current_rate = 1.0
        self.modo_ppt = False
        self._dirty = False
        self._autosave_path = None
        self.autosave_timer = QTimer(self)
        self.autosave_timer.timeout.connect(self._autosave_silencioso)
        self.autosave_timer.start(3000)
        self.ppt_fade_running = False
        self.ppt_fade_timer = QTimer(self)
        self.ppt_fade_timer.timeout.connect(self._ppt_fade_step)
        self.ppt_fade_steps = 0
        self.ppt_fade_current = 0
        self.ppt_fade_target = None
        self.ppt_fade_phase = "out"
        # Timeline: bloqueio de auto-next durante/após seek do usuário
        self._seeking_pgm = False
        self._telao_user_open = False
        self._audio_track_cache = {}
        self._vu_engine = None
        try:
            self._vu_engine = RealtimeVuEngine()
        except Exception as _e:
            print("[VU engine] init:", _e)
            self._vu_engine = None
        self._file_vu = None
        try:
            self._file_vu = FileVuProbe()
        except Exception as _e:
            print("[VU file] init:", _e)
            self._file_vu = None
        self._pyav_vu_last_t = 0.0
        self._pyav_vu_last_path = None
        self._pyav_vu_last_val = None
        self._ftb_black_active = False
        self._ftb_snapshot = None
        self._telao_toggle_guard = 0.0
        self._seeking_pvw = False
        self._seek_guard_until = 0.0
        self._project_path = None

        self.transition_running = False
        self.ftb_running = False
        self.transition_timer = QTimer(self)
        self.transition_timer.timeout.connect(self._transition_step)
        self.ftb_timer = QTimer(self)
        self.ftb_timer.timeout.connect(self._ftb_step)
        self._gpu_fader = None
        self._fader_manual_dragging = False
        self._fader_audio_state = None
        self._fader_seek_target_ms = None
        self._fader_commit_ts = 0.0
        self._fader_pending_mode = "FADE"
        self._fader_pending_ms = 500
        self._fader_was_manual = False
        self.transition_steps = 0
        self.transition_current_step = 0
        self.transition_target_path = None
        self.transition_start_vol = 100
        self.transition_phase = "out"
        self.ftb_steps = 0
        self.ftb_current_step = 0
        self.ftb_start_vol = 100

        self.thumbnail_cache = {}
        self.media_marks = {}
        # Miniaturas/duração rodam no ThumbWorker (fora da thread da GUI);
        # aqui ficam só os conjuntos de deduplicação.
        self._thumb_queued = set()
        self._still_thumb_queued = set()
        self._thumb_worker = None
        self._loading_pvw = False
        self._pending_pvw_path = None
        self._vlc_op_busy = False
        self._import_busy = False
        self._import_list = []
        self._import_pending = []
        self._import_done = 0
        self._import_total = 0
        self._import_errors = 0

        # --- Compositor permanente v3.0.0 (decisão antes da UI) ---
        self._comp_widget = None
        self._pvw_gl = None
        self._telao_gl = None
        self._comp_active = False
        self._comp_transition = False
        self._comp_hwdec_logged = set()
        self._comp_stats_last = 0.0
        # v3.1.0: PVW vivo estilo vMix + diagnóstico fotografável
        self._pvw_live_enabled = self._pvw_live_decide()
        self._pvw_operator_paused = False
        self._comp_hwdec_state = {}
        self._comp_fallback_reason = ""
        self._diag_dialog = None
        self._comp_enabled = self._comp_decide_enabled()
        if self._comp_enabled:
            print("[compositor] ativado (render API libmpv)")
        else:
            print("[compositor] desligado — caminho clássico v2.1.0")

        self.build_ui()

        # PVW: tem áudio, inicia mudo (usuário pode desmutar). TELÃO: sem áudio.
        _ra = bool(self._comp_enabled)
        try:
            self.pvw = MPVDeck(self.pvw_surface, "PVW", muted=True, no_audio=False, render_api=_ra)
        except Exception as e:
            print("[deck pvw]", e)
            self.pvw = None
        try:
            self.pgm = MPVDeck(self.pgm_surface, "PGM", muted=False, no_audio=False, render_api=_ra)
        except Exception as e:
            print("[deck pgm]", e)
            self.pgm = None
        if _ra and (self.pgm is None or self.pvw is None
                    or getattr(self.pgm, "player", None) is None
                    or getattr(self.pvw, "player", None) is None):
            # vo=libmpv recusado: recria os decks no caminho wid.
            print("[compositor] decks render API indisponíveis — fallback wid")
            self._comp_enabled = False
            self._comp_fallback_reason = \
                "decks render API indisponíveis (vo=libmpv recusado)"
            for _attr, _surf, _name, _muted in (
                    ("pvw", self.pvw_surface, "PVW", True),
                    ("pgm", self.pgm_surface, "PGM", False)):
                try:
                    _old = getattr(self, _attr)
                    if _old is not None:
                        _old.release()
                except Exception:
                    pass
                try:
                    setattr(self, _attr,
                            MPVDeck(_surf, _name, muted=_muted, no_audio=False))
                except Exception as e:
                    print(f"[deck {_attr} fallback]", e)
                    setattr(self, _attr, None)
        self._pvw_pfl = False  # PFL só PVW — isolado de PGM/TELÃO
        self._media_formats = {}  # path → formato (cada página PDF/PPT inclusa)
        try:
            self.pvw_aspect.force_blank()
            self.pgm_aspect.force_blank()
        except Exception:
            pass
        try:
            self.output = MPVDeck(self.output_window.surface, "TELÃO", muted=True, no_audio=True, low_latency=True)
        except Exception as e:
            print("[deck telao]", e)
            self.output = None
        # áudio só no PGM (e PVW se desmutado) — TELÃO silencioso de propósito

        # Rebind VLC quando a caixa 16:9 redimensiona
        try:
            if self.pvw is not None:
                self.pvw_aspect._on_resized = self.pvw._bind
            if self.pgm is not None:
                self.pgm_aspect._on_resized = self.pgm._bind
        except Exception:
            pass
        try:
            if getattr(self, "output", None) is not None:
                self.output_window.aspect._on_resized = self.output._bind
            self.output_window._on_geometry_change = self._on_telao_geometry_change
        except Exception:
            pass

        if self._comp_enabled:
            try:
                self._comp_setup()
            except Exception as e:
                print("[compositor] setup falhou — fallback:", e)
                self._comp_fallback(f"setup: {e}")

        self._update_engine_status()
        if not self._comp_active:
            self._comp_log(
                f"abriu em fallback: {self._comp_fallback_reason} "
                f"(MPV_OK={MPV_OK} erro={globals().get('MPV_ERROR', '')} "
                f"COMP_GL_OK={COMP_GL_OK})")
        self._connect()
        self._shortcuts()
        self._populate_monitors()

        try:
            if self.pgm is not None:
                self.pgm.set_volume(100)
        except Exception:
            pass
        self.output_window.hide()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_status)
        self.timer.start(80)
        try:
            self._start_vu_timer()
        except Exception:
            pass
        # pulse de visibilidade: confirma que os widgets existem (some em 1.2s)
        try:
            def _vu_hello():
                try:
                    if hasattr(self, "vu_l"):
                        self.vu_l.set_level(0.55)
                        self.vu_r.set_level(0.45)
                    if hasattr(self, "audio_meter"):
                        self.audio_meter.set_level(0.5)
                    if hasattr(self, "pvw_meter"):
                        self.pvw_meter.set_level(0.35)
                except Exception:
                    pass
                def _vu_bye():
                    try:
                        if hasattr(self, "vu_l"):
                            self.vu_l.set_level(0.0)
                            self.vu_r.set_level(0.0)
                        if hasattr(self, "audio_meter"):
                            self.audio_meter.set_level(0.0)
                        if hasattr(self, "pvw_meter"):
                            self.pvw_meter.set_level(0.0)
                    except Exception:
                        pass
                QTimer.singleShot(1200, _vu_bye)
            QTimer.singleShot(400, _vu_hello)
        except Exception:
            pass
        # Configurações do operador: restaura e passa a salvar
        try:
            self._restore_operator_settings()
            self._watch_operator_settings()
        except Exception as e:
            print("[config operador]", e)

    # ---------- configurações do operador (config.json) ----------
    # Mesmo mecanismo já existente (load/save_vmilk_config em
    # Documentos/A_Media_Presenter/config.json), chave "operador".
    _OPERATOR_WIDGETS = (
        # (chave, atributo, tipo) tipo: combo_texto|combo_data|int|bool
        ("transicao_modo", "transition_combo", "combo_texto"),
        ("fade_ms", "ppt_speed", "int"),
        ("duracao_ms", "duration_spin", "int"),
        ("fade_ppt", "ppt_fade_cb", "bool"),
        ("ftb_ms", "ftb_ms_spin", "int"),
        ("volume_pgm", "pgm_vol", "int"),
        ("volume_pvw", "pvw_vol", "int"),
        ("aspecto_telao", "aspect_combo", "combo_data"),
        ("auto_proximo", "auto_next_cb", "bool"),
        ("loop", "loop_cb", "bool"),
        ("fade_musica", "cb_music_crossfade", "bool"),
    )

    def _operator_settings_dict(self):
        data = {}
        for key, attr, kind in self._OPERATOR_WIDGETS:
            w = getattr(self, attr, None)
            if w is None:
                continue
            try:
                if kind == "combo_texto":
                    data[key] = w.currentText()
                elif kind == "combo_data":
                    data[key] = w.currentData()
                elif kind == "bool":
                    data[key] = bool(w.isChecked())
                else:
                    data[key] = int(w.value())
            except Exception as e:
                print(f"[config operador ler {key}]", e)
        # preserva chaves internas (não são widgets)
        try:
            op = (load_vmilk_config() or {}).get("operador") or {}
            if isinstance(op, dict):
                for _k in ("compositor", "pvw_vivo"):
                    if _k in op:
                        data[_k] = op[_k]
        except Exception:
            pass
        return data

    def _save_operator_settings(self):
        try:
            save_vmilk_config({"operador": self._operator_settings_dict()})
        except Exception as e:
            print("[config operador salvar]", e)

    def _schedule_operator_save(self, *_args):
        timer = getattr(self, "_operator_save_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(600)
            timer.timeout.connect(self._save_operator_settings)
            self._operator_save_timer = timer
        timer.start()  # debounce: arrastar slider não grava 100x

    def _watch_operator_settings(self):
        for _key, attr, kind in self._OPERATOR_WIDGETS:
            w = getattr(self, attr, None)
            if w is None:
                continue
            try:
                if kind in ("combo_texto", "combo_data"):
                    w.currentIndexChanged.connect(self._schedule_operator_save)
                elif kind == "bool":
                    w.toggled.connect(self._schedule_operator_save)
                else:
                    w.valueChanged.connect(self._schedule_operator_save)
            except Exception as e:
                print(f"[config operador watch {attr}]", e)

    def _restore_operator_settings(self):
        """Restaura sem disparar transições/efeitos colaterais."""
        try:
            cfg = (load_vmilk_config() or {}).get("operador") or {}
        except Exception as e:
            print("[config operador carregar]", e)
            return
        if not isinstance(cfg, dict) or not cfg:
            return
        for key, attr, kind in self._OPERATOR_WIDGETS:
            if key not in cfg:
                continue
            if key == "fade_ms":
                # Migração v3.2.0: config antiga salvou a barra em
                # 0 (slider permitia). 0/inválido volta p/ 500 ms e
                # a UI passa a mostrar o valor real usado.
                cfg = dict(cfg)
                _san = sanitize_fade_ms(cfg.get(key))
                self._fade_ms_migrated = (_san != cfg.get(key))
                cfg[key] = _san
            w = getattr(self, attr, None)
            if w is None:
                continue
            try:
                w.blockSignals(True)
                if kind == "combo_texto":
                    idx = w.findText(str(cfg[key]))
                    if idx >= 0:
                        w.setCurrentIndex(idx)
                elif kind == "combo_data":
                    for i in range(w.count()):
                        if w.itemData(i) == cfg[key]:
                            w.setCurrentIndex(i)
                            break
                elif kind == "bool":
                    w.setChecked(bool(cfg[key]))
                else:
                    w.setValue(int(cfg[key]))  # range do widget limita
            except Exception as e:
                print(f"[config operador restaurar {key}]", e)
            finally:
                try:
                    w.blockSignals(False)
                except Exception:
                    pass
        # efeitos que os sinais fariam, aplicados uma vez e sem ruído:
        try:
            self.ppt_speed_lbl.setText(f"{int(self.ppt_speed.value())} ms")
            if getattr(self, "_fade_ms_migrated", False):
                self._save_operator_settings()  # grava a migração já
        except Exception:
            pass
        try:
            self.auto_next = bool(self.auto_next_cb.isChecked())
            self.loop_current = bool(self.loop_cb.isChecked())
        except Exception:
            pass
        try:
            if getattr(self, "pgm", None) is not None:
                self.pgm.set_volume(int(self.pgm_vol.value()))
        except Exception as e:
            print("[config operador volume pgm]", e)
        try:
            self._apply_pvw_monitor_audio()
        except Exception as e:
            print("[config operador volume pvw]", e)

    def build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(8)

        # =====================================================
        # COLUNA ESQUERDA — PLAYLIST VERTICAL
        # =====================================================
        left = QFrame()
        left.setObjectName("leftPanel")
        left.setMinimumWidth(200)
        left.setMaximumWidth(420)
        left_l = QVBoxLayout(left)
        left_l.setContentsMargins(8, 8, 8, 8)
        left_l.setSpacing(6)

        pl_title = QLabel("PLAYLIST")
        pl_title.setObjectName("panelTitle")
        left_l.addWidget(pl_title)

        pl_btns = QHBoxLayout()
        self.add_btn = QPushButton("+")
        self.add_btn.setObjectName("addBlue")
        self.add_btn.setToolTip("Adicionar mídias")
        self.remove_btn = QPushButton("−")
        self.remove_btn.setToolTip("Remover selecionado")
        self.clear_btn = QPushButton("CLR")
        self.clear_btn.setToolTip("Limpar playlist")
        self.save_btn = QPushButton("SAVE")
        self.load_btn = QPushButton("LOAD")
        for b in (self.add_btn, self.remove_btn, self.clear_btn, self.save_btn, self.load_btn):
            b.setFixedHeight(28)
            b.setMinimumWidth(42)
            pl_btns.addWidget(b)
        left_l.addLayout(pl_btns)
        # CLR PVW / PGM criados aqui, mas colocados sob a coluna central
        self.clr_pvw_btn = QPushButton("CLR PVW")
        self.clr_pvw_btn.setToolTip("Limpa só o Preview (PVW)")
        self.clr_pgm_btn = QPushButton("CLR PGM")
        self.clr_pgm_btn.setToolTip("Limpa só o Programa (PGM)")

        self.playlist = PlaylistWidget()
        self.playlist.setObjectName("playlist")
        self.playlist.setMinimumWidth(220)
        self.playlist.setIconSize(QSize(72, 40))
        self.playlist.setUniformItemSizes(False)
        # espaço vertical para thumb 16:9 + 2 linhas de texto
        try:
            self.playlist.setStyleSheet(
                self.playlist.styleSheet()
                + "QListWidget::item{padding:4px 6px; min-height:48px;}"
            )
        except Exception:
            pass
        self.playlist.setSpacing(2)
        left_l.addWidget(self.playlist, 1)

        self.auto_next_cb = QCheckBox("Auto próximo")
        self.auto_next_cb.setChecked(True)
        left_l.addWidget(self.auto_next_cb)

        left_l.addWidget(QLabel("MONITOR (TELÃO)"))
        self.monitor_combo = QComboBox()
        left_l.addWidget(self.monitor_combo)
        left_l.addWidget(QLabel("ÁUDIO (PGM)"))
        self.audio_device_combo = QComboBox()
        self.audio_device_combo.setToolTip(
            "Para onde sai o som da mídia (PGM).\n"
            "Independente do monitor do cronômetro ou do TELÃO."
        )
        left_l.addWidget(self.audio_device_combo)

        # =====================================================
        # STUDIO (superior) — redimensionável via splitter
        # =====================================================
        studio = QWidget()
        right = QVBoxLayout(studio)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(6)

        # Header — branding A Media Presenter
        header = QFrame()
        header.setObjectName("header")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(10, 4, 10, 4)
        hl.setSpacing(8)
        self.logo_lbl = QLabel()
        self.logo_lbl.setObjectName("appLogo")
        self.logo_lbl.setFixedHeight(56)
        self.logo_lbl.setMinimumWidth(180)
        self.logo_lbl.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.logo_lbl.setStyleSheet("background: transparent; border: none;")
        try:
            base = app_base_dir()
            cwd = Path.cwd()
            user_folder = Path.home() / "Desktop"
            names = (
                "a_media_presenter_logo.png",
                "a_media_presenter.ico",
                "slid 1.png", "slid 1.jpg", "slid 1.jpeg", "slid 1.jfif", "slid 1.ico",
                "slid 2.png", "slid 2.jpg", "slid 2.jpeg", "slid 2.jfif", "slid 2.ico",
                "slide 1.png", "slide 1.jpg", "slide 1.jpeg", "slide 1.jfif",
                "slide 2.png", "slide 2.jpg", "slide 2.jpeg", "slide 2.jfif",
                "Slid 1.png", "Slid 2.png", "Slide 1.png", "Slide 2.png",
                "LOGO P 2.jfif",
                "LOGO P 2.jpg",
                "LOGO P 2.jpeg",
                "LOGO P 2.png",
                "logo.png",
                "logo.jpg",
                "logo.jpeg",
                "logo.ico",
            )
            dirs = [app_base_dir(), base, cwd, user_folder, Path.home() / "Documents" / "A_Media_Presenter", Path.home() / "Desktop"]
            _logo_candidates = []
            # recurso oficial primeiro (funciona no .exe PyInstaller)
            try:
                _rp = resource_path("a_media_presenter_logo.png")
                if _rp.is_file():
                    _logo_candidates.append(_rp)
            except Exception:
                pass
            for d in dirs:
                for n in names:
                    _logo_candidates.append(d / n)
            # varre a pasta do script por qualquer arquivo com "logo" no nome
            try:
                for f in base.iterdir():
                    if f.is_file() and f.suffix.lower() in {".png", ".jpg", ".jpeg", ".jfif", ".ico", ".webp", ".bmp"}:
                        low = f.name.lower()
                        if ("logo" in low or "media" in low or "slid" in low or "slide" in low
                                or f.name.upper().startswith("LOGO")):
                            _logo_candidates.append(f)  # varredura é último recurso
            except Exception:
                pass
            try:
                if user_folder.exists():
                    for f in user_folder.iterdir():
                        if f.is_file() and f.suffix.lower() in {".png", ".jpg", ".jpeg", ".jfif", ".ico", ".webp", ".bmp"}:
                            low = f.name.lower()
                            if ("logo" in low or "media" in low or "slid" in low or "slide" in low
                                    or f.name.upper().startswith("LOGO")):
                                _logo_candidates.append(f)  # varredura é último recurso
            except Exception:
                pass
            _pm = QPixmap()
            _found = None
            for _lp in _logo_candidates:
                try:
                    if not _lp.exists():
                        continue
                except Exception:
                    continue
                _pm = QPixmap(str(_lp))
                if _pm.isNull():
                    _qi = QImage(str(_lp))
                    if not _qi.isNull():
                        _pm = QPixmap.fromImage(_qi)
                if not _pm.isNull():
                    _found = _lp
                    break
            if not _pm.isNull():
                self.logo_lbl.setPixmap(_pm.scaledToHeight(52, Qt.SmoothTransformation))
                self.logo_lbl.setToolTip(f"A Media Presenter — {_found.name if _found else ''}")
                print(f"[logo] OK: {_found}")
            else:
                self.logo_lbl.setText("A Media Presenter")
                self.logo_lbl.setStyleSheet("color:#FF8C00; font-weight:800; font-size:16px;")
                print("[logo] NÃO encontrado. Coloque a_media_presenter_logo.png na pasta do .py")
        except Exception as e:
            print("[logo]", e)
            self.logo_lbl.setText("A Media Presenter")
        title = QLabel("")
        title.setObjectName("title")
        title.setVisible(False)
        self.autor_btn = QPushButton("A Media Presenter")
        self.autor_btn.setObjectName("autorBtn")
        self.autor_btn.setFixedHeight(22)
        self.autor_btn.setCursor(Qt.PointingHandCursor)
        self.autor_btn.setToolTip("A Media Presenter — sobre o autor / formação")
        self.live = QLabel("● OFFLINE")
        self.live.setObjectName("offline")
        self.diag_btn = QPushButton("DIAG")
        self.diag_btn.setObjectName("deckBtn")
        self.diag_btn.setFixedHeight(22)
        self.diag_btn.setCursor(Qt.PointingHandCursor)
        self.diag_btn.setToolTip(
            "Diagnóstico do fade/compositor: motor, hwdec, render "
            "ms/frame e intervalos da última transição (fotografável)")
        self.diag_btn.clicked.connect(self.show_diagnostics)
        hl.addWidget(self.logo_lbl)
        hl.addWidget(title)
        hl.addWidget(self.autor_btn)
        hl.addStretch()
        hl.addWidget(self.diag_btn)
        hl.addWidget(self.live)
        right.addWidget(header)

        # Fade PPT — linha no topo central (acima da coluna / Fullscreen)
        ppt_top = QHBoxLayout()
        ppt_top.setContentsMargins(0, 0, 0, 2)
        ppt_top.addStretch()
        self.ppt_fade_cb = QCheckBox("Fade PPT")
        self.ppt_fade_cb.setChecked(True)
        self.ppt_fade_cb.setToolTip(
            "Fade entre slides no Modo PPT.\n"
            "No Studio/vMix: a barra ao lado define a duração do TAKE (FADE/DIP)."
        )
        self.ppt_speed = QSlider(Qt.Horizontal)
        # v3.2.0: mínimo 100 ms — barra em 0 degenerava o FADE
        self.ppt_speed.setRange(FADE_MIN_MS, FADE_MAX_MS)
        self.ppt_speed.setValue(FADE_DEFAULT_MS)
        self.ppt_speed.setFixedWidth(160)
        self.ppt_speed.setFixedHeight(16)
        self.ppt_speed.setToolTip(
            "Duração do fade (100–1000 ms)\n"
            "• Modo PPT: transição entre slides\n"
            "• Studio/vMix: duração do TAKE quando TRANSIÇÃO = FADE ou DIP\n"
            "CUT (botão) continua sempre corte seco"
        )
        self.ppt_speed_lbl = QLabel("500 ms")
        self.ppt_speed_lbl.setStyleSheet("font-size:9px;color:#8E98A6;min-width:48px;")
        self.ppt_speed.valueChanged.connect(lambda v: self.ppt_speed_lbl.setText(f"{v} ms"))
        ppt_top.addWidget(self.ppt_fade_cb)
        ppt_top.addWidget(QLabel("Fade"))
        ppt_top.addWidget(self.ppt_speed)
        ppt_top.addWidget(self.ppt_speed_lbl)
        ppt_top.addStretch()
        right.addLayout(ppt_top)

        # ---- PVW | CONTROLES | PGM  (landscape, alinhado ao topo) ----
        center = QHBoxLayout()
        center.setSpacing(6)

        # ===== PVW — layout estilo vMix (barra + vídeo + timeline) =====
        pvw_col = QVBoxLayout()
        pvw_col.setSpacing(0)
        self.pvw_box = QFrame()
        self.pvw_box.setObjectName("deckBoxPvw")
        self.pvw_box.setMinimumHeight(100)
        self.pvw_box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        pvwl = QVBoxLayout(self.pvw_box)
        pvwl.setContentsMargins(0, 0, 0, 0)
        pvwl.setSpacing(0)
        # Barra de título (laranja como Preview do vMix)
        self.pvw_header = QFrame()
        self.pvw_header.setObjectName("pvwHeader")
        self.pvw_header.setFixedHeight(28)
        ph = QHBoxLayout(self.pvw_header)
        ph.setContentsMargins(8, 0, 8, 0)
        self.pvw_file = QLabel("PVW — nenhum vídeo")
        self.pvw_file.setObjectName("headerFile")
        ph.addWidget(self.pvw_file, 1)
        pvwl.addWidget(self.pvw_header)
        # Vídeo + HUD tempo
        self.pvw_surface = VideoSurface()
        self.pvw_aspect = AspectRatioBox(self.pvw_surface, aspect=16 / 9)
        self.pvw_aspect.setMinimumHeight(80)
        pvw_vid = QWidget()
        self._pvw_vid = pvw_vid
        pvw_vid.setStyleSheet("background:#000;")
        pvw_vlay = QVBoxLayout(pvw_vid)
        pvw_vlay.setContentsMargins(0, 0, 0, 0)
        pvw_vlay.setSpacing(0)
        pvw_vlay.addWidget(self.pvw_aspect, 1)
        self.pvw_time_hud = QLabel("00:00:00  /  00:00:00  /  00:00:00")
        self.pvw_time_hud.setObjectName("timeHud")
        self.pvw_time_hud.setAlignment(Qt.AlignCenter)
        self.pvw_time_hud.setFixedHeight(22)
        pvw_vlay.addWidget(self.pvw_time_hud)
        self.pvw_crono_layer = DeckCronoLayer(self, "pvw", pvw_vid)
        self.pvw_crono_layer.hide()
        pvwl.addWidget(pvw_vid, 1)
        # Rodapé: timeline + Restart + Play (como vMix)
        pvw_foot = QFrame()
        pvw_foot.setObjectName("deckFoot")
        pvw_foot.setFixedHeight(36)
        flp = QHBoxLayout(pvw_foot)
        flp.setContentsMargins(6, 4, 6, 4)
        flp.setSpacing(6)
        self.slider_pvw = TickSlider()
        self.time_current_pvw = QLabel("00:00")
        self.time_current_pvw.setVisible(False)
        self.time_total_pvw = QLabel("00:00")
        self.time_total_pvw.setVisible(False)
        self.pvw_restart_btn = QPushButton("Restart")
        self.pvw_restart_btn.setObjectName("deckBtn")
        self.pvw_restart_btn.setFixedHeight(26)
        self.pvw_play_btn = QPushButton("▶")
        self.pvw_play_btn.setObjectName("deckBtn")
        self.pvw_play_btn.setFixedSize(32, 26)
        self.pvw_pause_btn = QPushButton("Ⅱ")
        self.pvw_pause_btn.setObjectName("deckBtn")
        self.pvw_pause_btn.setFixedSize(28, 26)
        self.pvw_stop_btn = QPushButton("■")
        self.pvw_stop_btn.setObjectName("deckBtn")
        self.pvw_stop_btn.setFixedSize(28, 26)
        self.pvw_vol = QSlider(Qt.Horizontal)
        self.pvw_vol.setRange(0, 100)
        self.pvw_vol.setValue(70)
        self.pvw_vol.setFixedWidth(56)
        self.pvw_mute_btn = QPushButton("🔇")
        self.pvw_mute_btn.setObjectName("deckBtn")
        self.pvw_mute_btn.setFixedSize(30, 26)
        self.pvw_mute_btn.setCheckable(True)
        self.pvw_mute_btn.setChecked(True)
        self.pvw_mute_btn.setToolTip("Mute PVW (inicia mudo)")
        # PFL — pré-escuta só do PVW (nunca vai ao TELÃO; não mexe no PGM)
        self.pvw_pfl_btn = QPushButton("PFL")
        self.pvw_pfl_btn.setObjectName("deckBtn")
        self.pvw_pfl_btn.setFixedSize(36, 26)
        self.pvw_pfl_btn.setCheckable(True)
        self.pvw_pfl_btn.setChecked(False)
        self.pvw_pfl_btn.setToolTip(
            "PFL (Pre-Fader Listen)\n"
            "Pré-escuta o áudio do vídeo no PVW.\n"
            "Não sai no TELÃO · não altera o áudio do PGM."
        )
        self.pvw_meter = AudioLevelMeter()
        self.pvw_meter.setFixedWidth(50)
        flp.addWidget(self.slider_pvw, 1)
        flp.addWidget(self.pvw_restart_btn)
        flp.addWidget(self.pvw_play_btn)
        flp.addWidget(self.pvw_pause_btn)
        flp.addWidget(self.pvw_stop_btn)
        flp.addWidget(self.pvw_vol)
        flp.addWidget(self.pvw_mute_btn)
        flp.addWidget(self.pvw_pfl_btn)
        flp.addWidget(self.pvw_meter)
        pvwl.addWidget(pvw_foot)
        pvw_col.addWidget(self.pvw_box)
        center.addLayout(pvw_col, 5)

        # ===== CONTROLES CENTRAIS =====
        center_ctrl = QFrame()
        center_ctrl.setObjectName("centerCtrl")
        center_ctrl.setMinimumWidth(92)
        center_ctrl.setMaximumWidth(126)
        center_ctrl.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        ccl = QVBoxLayout(center_ctrl)
        ccl.setContentsMargins(6, 8, 6, 8)
        ccl.setSpacing(5)

        self.output_button = QPushButton("Fullscreen")
        self.output_button.setObjectName("telaoBtnOff")
        self.output_button.setMinimumHeight(36)
        ccl.addWidget(self.output_button)

        self.aspect_combo = QComboBox()
        self.aspect_combo.addItem("Original (Fit)", "fit")
        self.aspect_combo.addItem("Preencher (Stretch)", "stretch")
        self.aspect_combo.setCurrentIndex(0)
        self.aspect_combo.setToolTip(
            "TELÃO:\n"
            "Original (Fit) = proporção do vídeo\n"
            "Preencher (Stretch) = preenche a tela"
        )
        ccl.addWidget(self.aspect_combo)
        # Resolução fixa removida (excesso) — TELÃO usa o monitor inteiro
        self.telao_res_combo = None

        ccl.addSpacing(4)
        lbl = QLabel("TRANSIÇÃO")
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet("font-weight:800;color:#8E98A6;font-size:8px;")
        ccl.addWidget(lbl)

        self.transition_combo = QComboBox()
        self.transition_combo.addItems(["CUT", "FADE", "DIP"])
        self.transition_combo.setCurrentIndex(1)  # FADE (padrão vMix)
        ccl.addWidget(self.transition_combo)

        self.duration_spin = QSpinBox()
        self.duration_spin.setRange(100, 3000)
        self.duration_spin.setSingleStep(100)
        self.duration_spin.setValue(500)
        self.duration_spin.setSuffix(" ms")
        self.duration_spin.setToolTip(
            "Duração da coluna TRANSIÇÃO.\n"
            "No TAKE com FADE/DIP, a barra Fade (topo) tem prioridade se existir."
        )
        ccl.addWidget(self.duration_spin)

        self.cut_btn = QPushButton("CUT")
        self.cut_btn.setObjectName("cutButton")
        self.cut_btn.setMinimumHeight(30)
        ccl.addWidget(self.cut_btn)

        self.take_btn = QPushButton("TAKE →")
        self.take_btn.setObjectName("takeButton")
        self.take_btn.setMinimumHeight(48)
        self.take_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        ccl.addWidget(self.take_btn)

        self.modo_ppt_btn = QPushButton("Modo PPT")
        self.modo_ppt_btn.setObjectName("pptButtonOff")
        self.modo_ppt_btn.setCheckable(True)
        self.modo_ppt_btn.setMinimumHeight(30)
        self.modo_ppt_btn.setToolTip("OFF=verde (Studio/vMix) · ON=laranja (apresentação)")
        ccl.addWidget(self.modo_ppt_btn)

        self.ftb_btn = QPushButton("FTB")
        self.ftb_btn.setObjectName("ftbButton")
        self.ftb_btn.setMinimumHeight(28)
        self.ftb_btn.setToolTip(
            "Fade To Black (PGM + TELÃO juntos)\n"
            "1º clique: esmaece · 2º clique: restaura\n"
            "Duração: controle FTB ms abaixo"
        )
        ccl.addWidget(self.ftb_btn)

        ftb_row = QHBoxLayout()
        ftb_row.setContentsMargins(0, 0, 0, 0)
        ftb_row.setSpacing(4)
        ftb_lbl = QLabel("FTB")
        ftb_lbl.setStyleSheet("font-size:8px;color:#8E98A6;font-weight:700;")
        ftb_lbl.setFixedWidth(22)
        self.ftb_ms_spin = QSpinBox()
        self.ftb_ms_spin.setRange(100, 5000)
        self.ftb_ms_spin.setSingleStep(50)
        self.ftb_ms_spin.setValue(800)
        self.ftb_ms_spin.setSuffix(" ms")
        self.ftb_ms_spin.setToolTip(
            "Duração do fade FTB (entrada e saída)\n"
            "Independente do Fade PPT e da transição TAKE"
        )
        self.ftb_ms_spin.setFixedHeight(22)
        ftb_row.addWidget(ftb_lbl)
        ftb_row.addWidget(self.ftb_ms_spin, 1)
        ccl.addLayout(ftb_row)

        ccl.addStretch()
        center.addWidget(center_ctrl)

        # VU vertical fino ao lado direito da coluna central (estilo vMix)
        vu_wrap = QFrame()
        vu_wrap.setFixedWidth(22)
        vu_lay = QHBoxLayout(vu_wrap)
        vu_lay.setContentsMargins(2, 8, 2, 8)
        vu_lay.setSpacing(3)
        self.vu_l = VerticalAudioMeter()
        self.vu_r = VerticalAudioMeter()
        vu_lay.addWidget(self.vu_l)
        vu_lay.addWidget(self.vu_r)
        center.addWidget(vu_wrap)


        # ===== PGM — layout idêntico ao PVW (estilo vMix) =====
        pgm_col = QVBoxLayout()
        pgm_col.setSpacing(0)
        self.pgm_box = QFrame()
        self.pgm_box.setObjectName("deckBoxPgm")
        self.pgm_box.setMinimumHeight(100)
        self.pgm_box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        pgml = QVBoxLayout(self.pgm_box)
        pgml.setContentsMargins(0, 0, 0, 0)
        pgml.setSpacing(0)
        # Barra de título verde (Program do vMix)
        self.pgm_header = QFrame()
        self.pgm_header.setObjectName("pgmHeader")
        self.pgm_header.setFixedHeight(28)
        pgh = QHBoxLayout(self.pgm_header)
        pgh.setContentsMargins(8, 0, 8, 0)
        self.pgm_file = QLabel("PGM — nada no programa")
        self.pgm_file.setObjectName("headerFile")
        pgh.addWidget(self.pgm_file, 1)
        pgml.addWidget(self.pgm_header)
        # Vídeo + HUD
        self.pgm_surface = VideoSurface()
        self.pgm_aspect = AspectRatioBox(self.pgm_surface, aspect=16 / 9)
        self.pgm_aspect.setMinimumHeight(80)
        pgm_vid = QWidget()
        self._pgm_vid = pgm_vid
        pgm_vid.setStyleSheet("background:#000;")
        pgm_vlay = QVBoxLayout(pgm_vid)
        pgm_vlay.setContentsMargins(0, 0, 0, 0)
        pgm_vlay.setSpacing(0)
        pgm_vlay.addWidget(self.pgm_aspect, 1)
        self.pgm_time_hud = QLabel("00:00:00  /  00:00:00  /  00:00:00")
        self.pgm_time_hud.setObjectName("timeHud")
        self.pgm_time_hud.setAlignment(Qt.AlignCenter)
        self.pgm_time_hud.setFixedHeight(22)
        pgm_vlay.addWidget(self.pgm_time_hud)
        # Camada de cronômetro sobre o PGM (transparente, independente do VLC)
        self.pgm_crono_layer = DeckCronoLayer(self, "pgm", pgm_vid)
        self.pgm_crono_layer.hide()
        pgml.addWidget(pgm_vid, 1)
        # Rodapé: timeline + Restart + Play
        pgm_foot = QFrame()
        pgm_foot.setObjectName("deckFoot")
        pgm_foot.setFixedHeight(36)
        flg = QHBoxLayout(pgm_foot)
        flg.setContentsMargins(6, 4, 6, 4)
        flg.setSpacing(6)
        self.slider = TickSlider()
        self.time_current = QLabel("00:00")
        self.time_current.setVisible(False)
        self.time_total = QLabel("00:00")
        self.time_total.setVisible(False)
        self.pgm_restart_btn = QPushButton("Restart")
        self.pgm_restart_btn.setObjectName("deckBtn")
        self.pgm_restart_btn.setFixedHeight(26)
        self.pgm_play_btn = QPushButton("▶")
        self.pgm_play_btn.setObjectName("deckBtn")
        self.pgm_play_btn.setFixedSize(32, 26)
        self.pgm_pause_btn = QPushButton("Ⅱ")
        self.pgm_pause_btn.setObjectName("deckBtn")
        self.pgm_pause_btn.setFixedSize(28, 26)
        self.stop_btn = QPushButton("■")
        self.stop_btn.setObjectName("deckBtn")
        self.stop_btn.setFixedSize(28, 26)
        self.pgm_vol = QSlider(Qt.Horizontal)
        self.pgm_vol.setRange(0, 100)
        self.pgm_vol.setValue(100)
        self.pgm_vol.setMinimumWidth(48)
        self.pgm_vol.setMaximumWidth(90)
        self.pgm_vol.setFixedWidth(64)
        self.pgm_mute_btn = QPushButton("🔊")
        self.pgm_mute_btn.setObjectName("deckBtn")
        self.pgm_mute_btn.setFixedSize(30, 26)
        self.pgm_mute_btn.setCheckable(True)
        self.pgm_mute_btn.setToolTip("Mute PGM")
        self.audio_meter = AudioLevelMeter()
        self.audio_meter.setFixedWidth(50)
        self.loop_cb = QCheckBox("Loop")
        self.loop_cb.setToolTip("Loop do vídeo atual no PGM")
        flg.addWidget(self.slider, 1)
        flg.addWidget(self.pgm_restart_btn)
        flg.addWidget(self.pgm_play_btn)
        flg.addWidget(self.pgm_pause_btn)
        flg.addWidget(self.stop_btn)
        flg.addWidget(self.pgm_vol)
        flg.addWidget(self.pgm_mute_btn)
        flg.addWidget(self.audio_meter)
        flg.addWidget(self.loop_cb)
        pgml.addWidget(pgm_foot)
        pgm_col.addWidget(self.pgm_box)
        center.addLayout(pgm_col, 5)

        right.addLayout(center, 1)  # estica com o splitter

        # Fader manual horizontal (T-bar estilo vMix) sob os monitores:
        # repouso à esquerda (0% = PGM), arrastar p/ direita mistura o PVW.
        fader_wrap = QFrame()
        fader_wrap.setObjectName("faderWrap")
        fader_wrap.setFixedHeight(32)
        fw = QHBoxLayout(fader_wrap)
        fw.setContentsMargins(6, 2, 6, 2)
        fw.setSpacing(8)
        fader_lbl = QLabel("FADER")
        fader_lbl.setStyleSheet("font-weight:800;color:#8E98A6;font-size:9px;")
        self.fader_slider = QSlider(Qt.Horizontal)
        self.fader_slider.setObjectName("faderSlider")
        self.fader_slider.setRange(0, 1000)
        self.fader_slider.setValue(0)
        self.fader_slider.setMinimumWidth(300)
        self.fader_slider.setMaximumWidth(460)
        self.fader_slider.setToolTip(
            "Fader manual (T-bar): arraste para misturar PVW → PGM\n"
            "Solte depois da metade para completar; antes, volta sem cortar\n"
            "Usa o modo FADE/DIP da coluna TRANSIÇÃO (CUT vira FADE)"
        )
        self.fader_slider.setStyleSheet(
            "QSlider::groove:horizontal{height:10px;border-radius:5px;"
            "background:#232733;border:1px solid #3A4152;}"
            "QSlider::handle:horizontal{width:26px;height:22px;margin:-7px 0;"
            "border-radius:4px;background:#E8862E;border:1px solid #FFB25E;}"
            "QSlider::sub-page:horizontal{background:#7A4A16;border-radius:5px;}"
        )
        self.fader_pct = QLabel("0%")
        self.fader_pct.setFixedWidth(36)
        self.fader_pct.setAlignment(Qt.AlignCenter)
        self.fader_pct.setStyleSheet("font-weight:800;color:#E8EEF6;font-size:10px;")
        fw.addWidget(fader_lbl)
        fw.addWidget(self.fader_slider, 1)
        fw.addWidget(self.fader_pct)
        right.addWidget(fader_wrap, 0, Qt.AlignHCenter)

        # CLR PVW / PGM centralizados sob a coluna TAKE / Studio
        clr_wrap = QWidget()
        clr_wrap.setFixedHeight(34)
        clr_row = QHBoxLayout(clr_wrap)
        clr_row.setContentsMargins(0, 2, 0, 2)
        clr_row.setSpacing(10)
        self.clr_pvw_btn.setFixedHeight(28)
        self.clr_pvw_btn.setMinimumWidth(90)
        self.clr_pgm_btn.setFixedHeight(28)
        self.clr_pgm_btn.setMinimumWidth(90)
        self.clr_pvw_btn.setStyleSheet(
            "QPushButton{background:#3A2A20;color:#FFCCAA;border:1px solid #6A4030;border-radius:5px;font-weight:700;}"
        )
        self.clr_pgm_btn.setStyleSheet(
            "QPushButton{background:#3A2020;color:#FFAAAA;border:1px solid #6A3030;border-radius:5px;font-weight:700;}"
        )
        clr_row.addStretch(1)
        clr_row.addWidget(self.clr_pvw_btn)
        clr_row.addWidget(self.clr_pgm_btn)
        clr_row.addStretch(1)
        right.addWidget(clr_wrap, 0, Qt.AlignHCenter)

        # Rate / IN / OUT removidos a pedido do usuário
        self.rate_combo = None
        self.in_label = None
        self.out_label = None

        # Status
        footer = QFrame()
        fl = QHBoxLayout(footer)
        self.pvw_state = QLabel("PVW: vazio")
        self.pgm_state = QLabel("PGM: vazio")
        self.output_state = QLabel("TELÃO: fechado")
        self.trans_state = QLabel("")
        fl.addWidget(self.pvw_state)
        fl.addStretch()
        fl.addWidget(self.pgm_state)
        fl.addStretch()
        fl.addWidget(self.trans_state)
        fl.addStretch()
        fl.addWidget(self.output_state)
        right.addWidget(footer)

        # =====================================================
        # MÓDULO 2 — área redimensionável (splitter)
        # =====================================================
        mod2 = QFrame()
        self.mod2_zone = mod2
        # Área inferior do Studio: INPUTS fica acessível logo abaixo de PVW/PGM.
        # Download/Cronômetro continuam disponíveis como páginas independentes.
        mod2.setVisible(True)
        mod2.setObjectName("mod2Zone")
        mod2.setMinimumHeight(80)
        mod2.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        mod2.setAutoFillBackground(True)
        m2l = QVBoxLayout(mod2)
        m2l.setContentsMargins(8, 8, 8, 8)
        m2l.setSpacing(6)

        self.mod2_tabs = QTabWidget()
        self.mod2_tabs.setObjectName("mod2Tabs")

        # ---- Aba Inputs (vMix tiles) — motor próprio, isolado ----
        tab_inputs = QWidget()
        tab_inputs.setObjectName("ytTab")
        in_l = QVBoxLayout(tab_inputs)
        in_l.setContentsMargins(6, 6, 6, 6)
        in_l.setSpacing(4)
        in_btns = QHBoxLayout()
        in_btns.setSpacing(4)
        self.inputs_add_btn = QPushButton("+")
        self.inputs_add_btn.setObjectName("addBlue")
        self.inputs_add_btn.setToolTip("Adicionar Input")
        self.inputs_rm_btn = QPushButton("−")
        self.inputs_rm_btn.setToolTip("Remover Input selecionado")
        self.inputs_to_pvw_btn = QPushButton("→ PVW")
        self.inputs_to_pvw_btn.setToolTip("Preview")
        self.inputs_arm_btn = QPushButton("Arm")
        self.inputs_arm_btn.setToolTip(
            "ARM = preparar no Preview (PVW):\n"
            "carrega o vídeo, mostra o 1º frame e fica PAUSADO,\n"
            "pronto para você apertar TAKE e ir ao PGM.\n"
            "Não envia ao PGM nem ao TELÃO."
        )
        self.inputs_to_pgm_btn = QPushButton("→ PGM")
        self.inputs_to_pgm_btn.setToolTip("Programa (CUT)")
        for b in (self.inputs_add_btn, self.inputs_rm_btn, self.inputs_to_pvw_btn,
                  self.inputs_arm_btn, self.inputs_to_pgm_btn):
            b.setFixedHeight(26)
            b.setMinimumWidth(36)
            in_btns.addWidget(b)
        in_btns.addStretch()
        in_l.addLayout(in_btns)
        # Grade de boxes (estilo vMix) — tiles quadrados
        self.inputs_list = QListWidget()
        self.inputs_list.setObjectName("inputsGrid")
        self.inputs_list.setViewMode(QListWidget.IconMode)
        self.inputs_list.setFlow(QListView.LeftToRight)
        self.inputs_list.setWrapping(True)
        self.inputs_list.setResizeMode(QListWidget.Adjust)
        self.inputs_list.setMovement(QListWidget.Static)
        self.inputs_list.setIconSize(QSize(1, 1))
        self.inputs_list.setGridSize(QSize(152, 168))
        self.inputs_list.setSpacing(8)
        self.inputs_list.setUniformItemSizes(True)
        self.inputs_list.setWordWrap(True)
        self.inputs_list.setMinimumHeight(140)
        self.inputs_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        try:
            self.inputs_list.setDragEnabled(True)
            self.inputs_list.setAcceptDrops(False)
            self.inputs_list.setDragDropMode(QAbstractItemView.DragOnly)
            self.inputs_list.setDropIndicatorShown(True)
            self.inputs_list.setDefaultDropAction(Qt.MoveAction)
            self.inputs_list.setDragDropMode(QAbstractItemView.DragOnly)
        except Exception:
            pass
        try:
            self.inputs_list.setStyleSheet(
                "QListWidget#inputsGrid {"
                "  background: #0A0E14;"
                "  border: 1px solid #2A3848;"
                "  border-radius: 6px;"
                "  padding: 10px;"
                "  outline: none;"
                "}"
                "QListWidget#inputsGrid::item {"
                "  background: #151C28;"
                "  border: 2px solid #3A4A5C;"
                "  border-radius: 6px;"
                "  color: #E8EEF6;"
                "  font-size: 10px;"
                "  font-weight: 700;"
                "  padding-top: 4px;"
                "  margin: 4px;"
                "}"
                "QListWidget#inputsGrid::item:selected {"
                "  border: 2px solid #F0A030;"
                "  background: #1E2838;"
                "  color: #FFFFFF;"
                "}"
                "QListWidget#inputsGrid::item:hover {"
                "  border-color: #5A9BE0;"
                "}"
            )
        except Exception:
            pass
        in_l.addWidget(self.inputs_list, 1)
        self.inputs_status = QLabel("")
        self.inputs_status.setObjectName("mod2Text")
        self.inputs_status.setFixedHeight(16)
        in_l.addWidget(self.inputs_status)
        self.mod2_tabs.addTab(tab_inputs, "Inputs")

        # ---- Download YouTube · Vimeo · TikTok · Instagram · Facebook · X (somente download, sem API) ----
        tab_yt = QWidget()
        tab_yt.setObjectName("ytTab")
        yt_l = QVBoxLayout(tab_yt)
        yt_l.setContentsMargins(10, 10, 10, 10)
        yt_l.setSpacing(8)

        yt_info = QLabel(
            "Redes: YouTube · Vimeo · TikTok · Instagram · Facebook · X/Twitter e outros links públicos\n"
            "1) Cole o link e Baixar (≥1080p se existir) → entra na PLAYLIST\n"
            "2) Clique na mídia na playlist → carrega no PVW (preparar)\n"
            "3) TAKE / CUT → envia ao PGM e TELÃO quando quiser\n"
            "Pasta: Documentos/A_Media_Presenter/Downloads  ·  requer: pip install -U yt-dlp"
        )
        yt_info.setObjectName("mod2Text")
        yt_info.setWordWrap(True)
        yt_l.addWidget(yt_info)

        url_row = QHBoxLayout()
        self.yt_url = QLineEdit()
        self.yt_url.setObjectName("ytUrl")
        self.yt_url.setPlaceholderText("YouTube · Vimeo · TikTok · Instagram · Facebook · X/Twitter · link público…")
        self.yt_dl_btn = QPushButton("Baixar")
        self.yt_dl_btn.setObjectName("addBlue")
        self.yt_dl_btn.setMinimumWidth(100)
        self.yt_dl_btn.setToolTip(
            "Baixa vídeo público e adiciona à playlist\n"
            "YouTube, Vimeo, TikTok, Instagram, Facebook, X/Twitter e outros\n"
            "via yt-dlp — somente links públicos / permitidos"
        )
        self.yt_cancel_btn = QPushButton("Cancelar")
        self.yt_cancel_btn.setEnabled(False)
        self.yt_cancel_btn.setFixedWidth(80)
        self.yt_open_folder_btn = QPushButton("Pasta")
        self.yt_open_folder_btn.setFixedWidth(70)
        self.yt_open_folder_btn.setToolTip(str(downloads_dir()))
        url_row.addWidget(self.yt_url, 1)
        url_row.addWidget(self.yt_dl_btn)
        url_row.addWidget(self.yt_cancel_btn)
        url_row.addWidget(self.yt_open_folder_btn)
        yt_l.addLayout(url_row)

        self.yt_progress = QProgressBar()
        self.yt_progress.setRange(0, 100)
        self.yt_progress.setValue(0)
        self.yt_progress.setFixedHeight(16)
        yt_l.addWidget(self.yt_progress)

        self.yt_status = QLabel("Pronto — cole link público (YT, Vimeo, TikTok, IG…) e clique em Baixar")
        self.yt_status.setObjectName("mod2Text")
        yt_l.addWidget(self.yt_status)

        # Mantido por compatibilidade de tema; fluxo padrão = só playlist
        self.yt_auto_play = QCheckBox("Após baixar, selecionar na playlist")
        self.yt_auto_play.setChecked(True)
        self.yt_auto_play.setObjectName("mod2Check")
        self.yt_auto_play.setToolTip("Não envia ao PGM/TELÃO automaticamente")
        yt_l.addWidget(self.yt_auto_play)

        dl_lbl = QLabel("Clipes na aba Download — clique = playlist (ficam disponíveis aqui)")
        dl_lbl.setObjectName("mod2Text")
        yt_l.addWidget(dl_lbl)
        self.yt_list = QListWidget()
        self.yt_list.setObjectName("ytList")
        self.yt_list.setMinimumHeight(60)
        yt_l.addWidget(self.yt_list, 1)

        self.mod2_tabs.addTab(tab_yt, "Download")

        # ---- Aba Cronômetro (Módulo 3) — layout alinhado ----
        tab_crono = QWidget()
        tab_crono.setObjectName("ytTab")
        cl = QVBoxLayout(tab_crono)
        cl.setContentsMargins(10, 8, 10, 8)
        cl.setSpacing(8)

        tip = QLabel("Arraste / scroll no preview 16:9 → depois projete no monitor.")
        tip.setObjectName("mod2Text")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#AEB6C2; font-size:10px;")
        cl.addWidget(tip)

        top = QHBoxLayout()
        top.setSpacing(12)
        top.setAlignment(Qt.AlignTop)

        # Painel esquerdo (largura estável)
        left_wrap = QFrame()
        left_wrap.setObjectName("cronoLeftPanel")
        left_wrap.setMinimumWidth(320)
        left_wrap.setMaximumWidth(720)
        left_wrap.setMinimumHeight(120)
        left_wrap.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        left_wrap.setStyleSheet(
            "QFrame#cronoLeftPanel{background:#0E1218; border:1px solid #2A3848; border-radius:8px;}"
        )
        crono_left = QVBoxLayout(left_wrap)
        crono_left.setContentsMargins(10, 8, 10, 12)
        crono_left.setSpacing(6)

        # Dígitos centralizados
        dig_row = QHBoxLayout()
        dig_row.setSpacing(6)
        dig_row.setAlignment(Qt.AlignCenter)
        self.dig_min_dez = DigitoCronometro(600, self)
        self.dig_min_uni = DigitoCronometro(60, self)
        sep1 = QLabel(":")
        sep1.setStyleSheet("color:#00FFCC; font: bold 36px Consolas;")
        sep1.setAlignment(Qt.AlignCenter)
        sep1.setFixedSize(20, 88)
        self.dig_seg_dez = DigitoCronometro(10, self)
        self.dig_seg_uni = DigitoCronometro(1, self)
        for w in (self.dig_min_dez, self.dig_min_uni, sep1, self.dig_seg_dez, self.dig_seg_uni):
            dig_row.addWidget(w, 0, Qt.AlignCenter)
        crono_left.addLayout(dig_row)

        self.lbl_crono_preview = QLabel("00:00")
        self.lbl_crono_preview.setAlignment(Qt.AlignCenter)
        self.lbl_crono_preview.setFixedHeight(32)
        self.lbl_crono_preview.setStyleSheet(
            "color:#00FFCC; font: bold 20px Consolas; background:#0A0E14; "
            "border:1px solid #2A4050; border-radius:6px;"
        )
        crono_left.addWidget(self.lbl_crono_preview)

        self.lbl_relogio_mod = QLabel(QTime.currentTime().toString("HH:mm:ss"))
        self.lbl_relogio_mod.setAlignment(Qt.AlignCenter)
        self.lbl_relogio_mod.setStyleSheet("color:#AEB6C2; font: bold 12px Consolas;")
        crono_left.addWidget(self.lbl_relogio_mod)

        # Play / pause / reset + checks
        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)
        self.btn_crono_play = QPushButton("▶")
        self.btn_crono_pause = QPushButton("⏸")
        self.btn_crono_reset = QPushButton("↺")
        for b in (self.btn_crono_play, self.btn_crono_pause, self.btn_crono_reset):
            b.setFixedHeight(30)
            b.setMinimumWidth(40)
            btn_row.addWidget(b)
        self.cb_show_cron = QCheckBox("Crono")
        self.cb_show_cron.setChecked(True)
        self.cb_show_rel = QCheckBox("Relógio")
        self.cb_show_rel.setChecked(True)
        for c in (self.cb_show_cron, self.cb_show_rel):
            c.setObjectName("mod2Check")
            btn_row.addWidget(c)
        crono_left.addLayout(btn_row)

        # Regressiva / progressiva / aviso ao zerar (ideia Cronômetro standalone)
        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        self.cb_crono_regressiva = QCheckBox("Regressiva")
        self.cb_crono_regressiva.setChecked(True)
        self.cb_crono_regressiva.setObjectName("mod2Check")
        self.cb_crono_regressiva.setToolTip("Marcado: conta para baixo · Desmarcado: progressiva (sobe)")
        self.cb_crono_expired = QCheckBox("Aviso ao zerar")
        self.cb_crono_expired.setChecked(True)
        self.cb_crono_expired.setObjectName("mod2Check")
        self.cb_crono_expired.setToolTip("Ao zerar: TEMPO ESGOTADO + contagem do atraso (excedente)")
        mode_row.addWidget(self.cb_crono_regressiva)
        mode_row.addWidget(self.cb_crono_expired)
        crono_left.addLayout(mode_row)

        exp_row = QHBoxLayout()
        exp_row.setSpacing(6)
        self.btn_crono_force_expired = QPushButton("Tempo esgotado")
        self.btn_crono_force_expired.setToolTip("Força tela vermelha TEMPO ESGOTADO + atraso")
        self.btn_crono_clear_expired = QPushButton("Limpar aviso")
        self.btn_crono_clear_expired.setToolTip("Remove TEMPO ESGOTADO e zera o excedente")
        self.lbl_crono_overtime = QLabel("")
        self.lbl_crono_overtime.setStyleSheet("color:#FF8866; font-weight:800; font-size:12px;")
        exp_row.addWidget(self.btn_crono_force_expired)
        exp_row.addWidget(self.btn_crono_clear_expired)
        exp_row.addWidget(self.lbl_crono_overtime, 1)
        crono_left.addLayout(exp_row)

        # Tamanho / cor / centro
        size_row = QHBoxLayout()
        size_row.setSpacing(6)
        lbl_tam = QLabel("Tam")
        lbl_tam.setFixedWidth(32)
        size_row.addWidget(lbl_tam)
        self.spin_fonte_crono = QSpinBox()
        self.spin_fonte_crono.setRange(24, 400)
        self.spin_fonte_crono.setValue(140)
        self.spin_fonte_crono.setMinimumWidth(78)
        self.spin_fonte_crono.setFixedHeight(32)
        self.spin_fonte_crono.setStyleSheet(
            "QSpinBox{background:#0F131A;color:#E8EEF6;border:1px solid #3A5568;"
            "border-radius:4px;padding:2px 6px;font-size:13px;}"
            "QSpinBox::up-button,QSpinBox::down-button{width:18px;}"
        )
        size_row.addWidget(self.spin_fonte_crono)
        self.spin_fonte_rel = QSpinBox()
        self.spin_fonte_rel.setRange(16, 300)
        self.spin_fonte_rel.setValue(80)
        self.spin_fonte_rel.setMinimumWidth(78)
        self.spin_fonte_rel.setFixedHeight(32)
        self.spin_fonte_rel.setStyleSheet(
            "QSpinBox{background:#0F131A;color:#E8EEF6;border:1px solid #3A5568;"
            "border-radius:4px;padding:2px 6px;font-size:13px;}"
            "QSpinBox::up-button,QSpinBox::down-button{width:18px;}"
        )
        size_row.addWidget(self.spin_fonte_rel)
        self.btn_crono_cor = QPushButton("Cor")
        self.btn_crono_cor.setFixedSize(48, 32)
        self.btn_crono_cor.setStyleSheet("background:#00FFCC; color:#000; font-weight:700;")
        size_row.addWidget(self.btn_crono_cor)
        self.btn_crono_centro = QPushButton("Centro")
        self.btn_crono_centro.setFixedHeight(32)
        size_row.addWidget(self.btn_crono_centro)
        crono_left.addLayout(size_row)

        # Saída
        out_row = QHBoxLayout()
        out_row.setSpacing(6)
        self.combo_crono_modo = QComboBox()
        self.combo_crono_modo.addItem("1 monitor", "individual")
        self.combo_crono_modo.addItem("Todos", "todos")
        self.combo_crono_modo.setFixedWidth(100)
        out_row.addWidget(self.combo_crono_modo)
        self.combo_saida_crono = QComboBox()
        out_row.addWidget(self.combo_saida_crono, 1)
        self.cb_crono_transparent = None
        crono_left.addLayout(out_row)

        # Ações — Projetar e Blackout (mesmos botões; só cabem no painel sem cortar)
        act_row = QHBoxLayout()
        act_row.setSpacing(8)
        act_row.setContentsMargins(0, 2, 0, 2)
        self.btn_crono_monitor = QPushButton("Projetar")
        self.btn_crono_monitor.setFixedHeight(30)
        self.btn_crono_monitor.setToolTip("Abre o cronômetro no monitor escolhido")
        self.btn_crono_monitor.setStyleSheet(
            "QPushButton{background:#2A5080;color:#FFF;font-weight:700;border-radius:5px;padding:4px 12px;}"
        )
        act_row.addWidget(self.btn_crono_monitor, 1)
        self.btn_crono_fechar = QPushButton("Blackout")
        self.btn_crono_fechar.setCheckable(True)
        self.btn_crono_fechar.setFixedHeight(30)
        self.btn_crono_fechar.setToolTip("Oculta o cronômetro nas projeções")
        self.btn_crono_fechar.setStyleSheet(
            "QPushButton{background:#4A3030;color:#FFCCCC;border-radius:5px;padding:4px 10px;}"
            "QPushButton:checked{background:#AA3333;color:#FFF;font-weight:700;}"
        )
        act_row.addWidget(self.btn_crono_fechar, 1)
        crono_left.addLayout(act_row)
        self.btn_crono_telao = None
        crono_left.addStretch(1)

        # Preview 16:9 à direita
        self.crono_preview = CronoPreviewWidget(self)
        self.crono_preview.setMinimumSize(320, 200)
        self.crono_preview.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        top.addWidget(left_wrap, 3)
        top.addWidget(self.crono_preview, 3)
        cl.addLayout(top, 1)

        self.lista_saida_crono = None
        self.cb_pvw_overlay = None
        self.cb_pgm_overlay = None
        self.cb_crono_pip = None
        self.btn_crono_to_pl = None
        self.cb_telao_overlay = None

        self.mod2_tabs.addTab(tab_crono, "Cronômetro")

        # ---- Aba Músicas (player de áudio independente do VLC) ----
        tab_music = QWidget()
        tab_music.setObjectName("ytTab")
        ml = QHBoxLayout(tab_music)
        ml.setContentsMargins(8, 6, 8, 6)
        ml.setSpacing(10)

        # Lista
        col_list = QVBoxLayout()
        hdr = QLabel("🎵 Playlist de áudio")
        hdr.setStyleSheet("color:#00FFCC; font-weight:700;")
        col_list.addWidget(hdr)
        self.music_list = QListWidget()
        self.music_list.setStyleSheet(
            "QListWidget{background:#0C1018; color:#E8EEF6; border:1px solid #2A4050; border-radius:6px;}"
            "QListWidget::item{padding:5px 8px; border-bottom:1px solid #1A2430;}"
            "QListWidget::item:selected{background:#1E4A6A; color:#FFF;}"
            "QListWidget::item:hover{background:#162030;}"
        )
        col_list.addWidget(self.music_list, 1)
        row_add = QHBoxLayout()
        self.btn_music_add = QPushButton("＋ Adicionar")
        self.btn_music_add.setStyleSheet(
            "QPushButton{background:#1E6AD4;color:#FFF;font-weight:700;border-radius:5px;padding:5px 12px;}"
        )
        self.btn_music_remove = QPushButton("Remover")
        self.btn_music_clear = QPushButton("Limpar")
        for b in (self.btn_music_remove, self.btn_music_clear):
            b.setStyleSheet(
                "QPushButton{background:#2A3344;color:#DDD;border-radius:5px;padding:5px 10px;}"
            )
        row_add.addWidget(self.btn_music_add)
        row_add.addWidget(self.btn_music_remove)
        row_add.addWidget(self.btn_music_clear)
        col_list.addLayout(row_add)
        ml.addLayout(col_list, 2)

        # Player
        col_play = QVBoxLayout()
        col_play.setSpacing(8)
        top_m = QHBoxLayout()
        self.lbl_music_cover = QLabel()
        self.lbl_music_cover.setFixedSize(96, 96)
        self.lbl_music_cover.setAlignment(Qt.AlignCenter)
        self.lbl_music_cover.setStyleSheet(
            "background:#0A0E14; border:1px solid #2A4050; border-radius:8px; color:#5A6570;"
        )
        self.lbl_music_cover.setText("♪")
        top_m.addWidget(self.lbl_music_cover)
        self.lbl_music_title = QLabel("Nenhuma faixa")
        self.lbl_music_title.setStyleSheet(
            "color:#F0F4F8; font-size:15px; font-weight:700; background:#0A0E14; "
            "border:1px solid #2A4050; border-radius:6px; padding:10px;"
        )
        self.lbl_music_title.setWordWrap(True)
        top_m.addWidget(self.lbl_music_title, 1)
        col_play.addLayout(top_m)

        # VU + timeline
        mid = QHBoxLayout()
        self.music_vu = StereoVU()
        self.music_vu.setFixedWidth(36)
        self.music_vu.setMinimumHeight(100)
        mid.addWidget(self.music_vu)
        right_mid = QVBoxLayout()
        self.slider_music = QSlider(Qt.Horizontal)
        self.slider_music.setRange(0, 1000)
        self.slider_music.setStyleSheet(
            "QSlider::groove:horizontal{height:8px;background:#1A2030;border-radius:4px;}"
            "QSlider::sub-page:horizontal{background:#00AA88;border-radius:4px;}"
            "QSlider::handle:horizontal{width:14px;margin:-4px 0;background:#00FFCC;border-radius:7px;}"
        )
        right_mid.addWidget(self.slider_music)
        self.lbl_music_time = QLabel("00:00  /  00:00")
        self.lbl_music_time.setStyleSheet("color:#8E98A6; font: 11px Consolas;")
        self.lbl_music_time.setAlignment(Qt.AlignCenter)
        right_mid.addWidget(self.lbl_music_time)
        mid.addLayout(right_mid, 1)
        col_play.addLayout(mid)

        # Transport
        tr = QHBoxLayout()
        self.btn_music_prev = QPushButton("⏮")
        self.btn_music_play = QPushButton("▶")
        self.btn_music_stop = QPushButton("⏹")
        self.btn_music_next = QPushButton("⏭")
        for b in (self.btn_music_prev, self.btn_music_play, self.btn_music_stop, self.btn_music_next):
            b.setFixedSize(56, 48)
            b.setStyleSheet(
                "QPushButton{background:#1A3040;color:#00FFCC;font-size:14px;font-weight:700;"
                "border:1px solid #2A5560;border-radius:6px;}"
                "QPushButton:hover{background:#2A5060;}"
            )
        self.btn_music_play.setStyleSheet(
            "QPushButton{background:#107C41;color:#FFF;font-size:14px;font-weight:700;"
            "border:1px solid #00C853;border-radius:6px;}"
            "QPushButton:hover{background:#149C52;}"
        )
        tr.addStretch()
        for b in (self.btn_music_prev, self.btn_music_play, self.btn_music_stop, self.btn_music_next):
            tr.addWidget(b)
        tr.addStretch()
        col_play.addLayout(tr)

        # Volume / loop
        vr = QHBoxLayout()
        self.btn_music_mute = QPushButton("🔊")
        self.btn_music_mute.setCheckable(True)
        self.btn_music_mute.setFixedWidth(36)
        self.slider_music_vol = QSlider(Qt.Horizontal)
        self.slider_music_vol.setRange(0, 100)
        self.slider_music_vol.setValue(80)
        self.slider_music_vol.setFixedWidth(120)
        self.lbl_music_vol = QLabel("80%")
        self.lbl_music_vol.setFixedWidth(36)
        self.lbl_music_vol.setStyleSheet("color:#00FFCC; font: 11px Consolas;")
        self.cb_music_loop = QCheckBox("Loop faixa")
        self.cb_music_loop.setObjectName("mod2Check")
        self.cb_music_auto = QCheckBox("Auto next")
        self.cb_music_auto.setChecked(True)
        self.cb_music_auto.setObjectName("mod2Check")
        self.cb_music_crossfade = QCheckBox("Fade")
        self.cb_music_crossfade.setChecked(True)
        self.cb_music_crossfade.setObjectName("mod2Check")
        self.cb_music_crossfade.setToolTip("Crossfade suave entre faixas no auto-next")
        self.spin_music_fade = QSpinBox()
        self.spin_music_fade.setRange(200, 5000)
        self.spin_music_fade.setValue(1200)
        self.spin_music_fade.setSuffix(" ms")
        self.spin_music_fade.setFixedWidth(80)
        self.spin_music_fade.setToolTip("Duração do crossfade")
        vr.addWidget(self.btn_music_mute)
        vr.addWidget(self.slider_music_vol)
        vr.addWidget(self.lbl_music_vol)
        vr.addWidget(self.cb_music_loop)
        vr.addWidget(self.cb_music_auto)
        vr.addWidget(self.cb_music_crossfade)
        vr.addWidget(self.spin_music_fade)
        vr.addStretch()
        col_play.addLayout(vr)

        tip_m = QLabel("Independente do VLC · só áudio · não interfere em PVW/PGM/TELÃO")
        tip_m.setStyleSheet("color:#6A7380; font-size:10px;")
        col_play.addWidget(tip_m)
        col_play.addStretch()
        ml.addLayout(col_play, 3)

        if not QT_MM_OK:
            warn = QLabel("Instale suporte multimídia do Qt (PySide6.QtMultimedia).")
            warn.setStyleSheet("color:#FF8888;")
            col_play.insertWidget(0, warn)

        self.mod2_tabs.addTab(tab_music, "Músicas")

        # ---- Aba Câmera — layout alinhado (controles | preview 16:9) ----
        tab_cam = QWidget()
        tab_cam.setObjectName("ytTab")
        cl_cam = QVBoxLayout(tab_cam)
        cl_cam.setContentsMargins(6, 4, 6, 4)
        cl_cam.setSpacing(4)

        tip_cam = QLabel(
            "Captura 1080p · câmera ou imagem · fundo colorido · arraste/scroll no preview · ESC fecha projeção no monitor do moderador"
        )
        tip_cam.setStyleSheet("color:#AEB6C2; font-size:9px;")
        tip_cam.setWordWrap(True)
        tip_cam.setMaximumHeight(28)
        cl_cam.addWidget(tip_cam)

        # Fonte da captura (estilo Cronômetro): câmera / imagem / fundo
        cap_src = QHBoxLayout()
        cap_src.setSpacing(6)
        self.btn_cam_image = QPushButton("Imagem…")
        self.btn_cam_image.setToolTip("Usar imagem estática como captura (estilo Cronômetro)")
        self.btn_cam_clear_image = QPushButton("Limpar img")
        lbl_cam_bg = QLabel("Fundo")
        lbl_cam_bg.setStyleSheet("color:#AEB6C2; font-size:10px;")
        self.btn_cam_bg = QPushButton("")
        self.btn_cam_bg.setFixedSize(26, 26)
        self.btn_cam_bg.setToolTip("Cor de fundo da tela de captura")
        self.btn_cam_bg.setStyleSheet(
            "QPushButton{background:#101820; border:1px solid #3A5568; border-radius:4px;}"
        )
        self._cam_still_path = None
        self._cam_bg_color = QColor("#000000")
        cap_src.addWidget(self.btn_cam_image)
        cap_src.addWidget(self.btn_cam_clear_image)
        cap_src.addWidget(lbl_cam_bg)
        cap_src.addWidget(self.btn_cam_bg)
        cap_src.addStretch(1)
        cl_cam.addLayout(cap_src)

        top_cam = QHBoxLayout()
        top_cam.setSpacing(12)
        top_cam.setAlignment(Qt.AlignTop)

        cam_left_wrap = QFrame()
        cam_left_wrap.setObjectName("camLeftPanel")
        cam_left_wrap.setMinimumWidth(340)
        cam_left_wrap.setMaximumWidth(900)
        cam_left_wrap.setMinimumHeight(160)
        cam_left_wrap.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        cam_left_wrap.setStyleSheet(
            "QFrame#camLeftPanel{background:#0E1218; border:1px solid #2A3848; border-radius:8px;}"
        )
        cam_outer = QVBoxLayout(cam_left_wrap)
        cam_outer.setContentsMargins(6, 4, 6, 4)
        cam_outer.setSpacing(4)

        t_cam = QLabel("📷 Captura")
        t_cam.setStyleSheet("color:#00FFCC; font-weight:700; font-size:13px;")
        cam_outer.addWidget(t_cam)

        # --- Saídas sempre visíveis no topo (não somem no rodapé) ---
        mon_row = QHBoxLayout()
        mon_row.setSpacing(6)
        self.combo_cam_modo = QComboBox()
        self.combo_cam_modo.addItem("1 monitor", "individual")
        self.combo_cam_modo.addItem("Todos", "todos")
        self.combo_cam_modo.setFixedWidth(100)
        mon_row.addWidget(self.combo_cam_modo)
        self.combo_cam_monitor = QComboBox()
        mon_row.addWidget(self.combo_cam_monitor, 1)
        cam_outer.addLayout(mon_row)
        # lista multi-seleção (modo Selecionar) — independente do TELÃO/playlist
        self.lista_cam_monitores = QListWidget()
        self.lista_cam_monitores.setMaximumHeight(48)
        self.lista_cam_monitores.setToolTip("Marque 1 ou mais monitores (modo Selecionar)")
        self.lista_cam_monitores.setEnabled(False)
        cam_outer.addWidget(self.lista_cam_monitores)

        act_row = QHBoxLayout()
        act_row.setSpacing(6)
        self.btn_cam_to_telao = QPushButton("→ TELÃO")
        self.btn_cam_to_telao.setCheckable(True)
        self.btn_cam_to_telao.setMinimumHeight(26)
        self.btn_cam_to_telao.setToolTip("Overlay sobre a mídia (não substitui)")
        self.btn_cam_to_telao.setStyleSheet(
            "QPushButton{background:#107C41;color:#FFF;font-weight:700;border-radius:4px;padding:2px 6px;font-size:11px;}"
            "QPushButton:checked{background:#00AA66;color:#001010;}"
        )
        self.btn_cam_project = QPushButton("Projetar")
        self.btn_cam_project.setMinimumHeight(26)
        self.btn_cam_project.setStyleSheet(
            "QPushButton{background:#2A5080;color:#FFF;font-weight:700;border-radius:4px;padding:2px 6px;font-size:11px;}"
        )
        self.btn_cam_blackout = QPushButton("Blackout")
        self.btn_cam_blackout.setCheckable(True)
        self.btn_cam_blackout.setMinimumHeight(26)
        self.btn_cam_blackout.setStyleSheet(
            "QPushButton{background:#4A3030;color:#FFCCCC;border-radius:4px;padding:2px 6px;font-size:11px;}"
            "QPushButton:checked{background:#AA3333;color:#FFF;}"
        )
        act_row.addWidget(self.btn_cam_to_telao, 1)
        act_row.addWidget(self.btn_cam_project, 1)
        act_row.addWidget(self.btn_cam_blackout, 1)
        cam_outer.addLayout(act_row)
        self.btn_cam_to_pvw = None

        # status + pânico discreto (canto)
        st_row = QHBoxLayout()
        st_row.setSpacing(6)
        self.lbl_cam_status = QLabel("Câmera parada")
        self.lbl_cam_status.setWordWrap(True)
        self.lbl_cam_status.setStyleSheet("color:#AEB6C2; font-size:10px;")
        st_row.addWidget(self.lbl_cam_status, 1)
        self.btn_cam_panic = QPushButton("Pânico")
        self.btn_cam_panic.setFixedSize(56, 22)
        self.btn_cam_panic.setToolTip(
            "Desliga câmera/projeções à força se o TELÃO travar."
        )
        self.btn_cam_panic.setStyleSheet(
            "QPushButton{background:#6A1010;color:#FFB0B0;font-size:10px;font-weight:700;"
            "border-radius:4px;border:1px solid #A03030;padding:0 4px;}"
            "QPushButton:hover{background:#901818;color:#FFF;}"
        )
        st_row.addWidget(self.btn_cam_panic, 0, Qt.AlignRight | Qt.AlignVCenter)
        cam_outer.addLayout(st_row)

        # --- Controles secundários (podem rolar se a área for baixa) ---
        cam_scroll = QScrollArea()
        cam_scroll.setWidgetResizable(True)
        cam_scroll.setFrameShape(QFrame.NoFrame)
        cam_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        cam_scroll.setStyleSheet("QScrollArea{background:transparent; border:none;}")
        cam_scroll_inner = QWidget()
        cam_scroll_inner.setStyleSheet("background:transparent;")
        cam_left = QVBoxLayout(cam_scroll_inner)
        cam_left.setContentsMargins(0, 4, 0, 4)
        cam_left.setSpacing(6)

        cam_left.addWidget(QLabel("Dispositivo de vídeo"))
        self.combo_camera = QComboBox()
        self.combo_camera.setMinimumHeight(28)
        cam_left.addWidget(self.combo_camera)
        self.combo_camera2 = QComboBox()
        self.combo_camera2.hide()

        cam_left.addWidget(QLabel("Áudio"))
        self.combo_cam_audio = QComboBox()
        self.combo_cam_audio.setMinimumHeight(28)
        cam_left.addWidget(self.combo_cam_audio)

        row_cam_btn = QHBoxLayout()
        row_cam_btn.setSpacing(6)
        self.btn_cam_preview = QPushButton("▶ Preview")
        self.btn_cam_preview.setCheckable(True)
        self.btn_cam_preview.setMinimumHeight(26)
        self.btn_cam_preview.setStyleSheet(
            "QPushButton{background:#1A3A4A;color:#00FFCC;font-weight:700;border-radius:5px;padding:4px 12px;}"
            "QPushButton:checked{background:#00AA88;color:#001010;}"
        )
        self.btn_cam_refresh = QPushButton("↻")
        self.btn_cam_refresh.setFixedSize(32, 26)
        row_cam_btn.addWidget(self.btn_cam_preview, 1)
        row_cam_btn.addWidget(self.btn_cam_refresh)
        cam_left.addLayout(row_cam_btn)

        cam_left.addWidget(QLabel("Formato / recorte"))
        self.combo_cam_shape = QComboBox()
        for lab, val in (
            ("Original", "full"),
            ("Retângulo horizontal", "rect_h"),
            ("Retângulo vertical", "rect_v"),
            ("Quadrado", "square"),
            ("Círculo / bola", "circle"),
        ):
            self.combo_cam_shape.addItem(lab, val)
        self.combo_cam_shape.setMinimumHeight(24)
        cam_left.addWidget(self.combo_cam_shape)
        self.combo_cam_compose = QComboBox()
        self.combo_cam_compose.addItem("Somente Cam 1", "c1")
        self.combo_cam_compose.hide()

        vol_row = QHBoxLayout()
        vol_row.setSpacing(6)
        vol_row.addWidget(QLabel("Vol"))
        self.slider_cam_in_vol = QSlider(Qt.Horizontal)
        self.slider_cam_in_vol.setRange(0, 100)
        self.slider_cam_in_vol.setValue(80)
        vol_row.addWidget(self.slider_cam_in_vol, 1)
        self.lbl_cam_in_vol = QLabel("80%")
        self.lbl_cam_in_vol.setFixedWidth(36)
        vol_row.addWidget(self.lbl_cam_in_vol)
        self.btn_cam_mute = QPushButton("🔇")
        self.btn_cam_mute.setCheckable(True)
        self.btn_cam_mute.setChecked(True)  # inicia em mute — só desmuta manual
        self.btn_cam_mute.setFixedSize(32, 26)
        self.btn_cam_mute.setToolTip("Áudio da captura (inicia em mute)")
        vol_row.addWidget(self.btn_cam_mute)
        cam_left.addLayout(vol_row)

        self.cam_vu = StereoVU()
        self.cam_vu.setFixedWidth(24)
        self.cam_vu.setMinimumHeight(40)
        self.cam_vu.setMaximumHeight(48)
        cam_left.addWidget(self.cam_vu)

        cam_scroll.setWidget(cam_scroll_inner)
        cam_outer.addWidget(cam_scroll, 1)

        self.cam_preview = CamPreviewWidget(self)
        # preview menor que a coluna de comandos (~45% vs ~55%)
        self.cam_preview.setMinimumSize(220, 124)
        self.cam_preview.setMaximumWidth(520)
        self.cam_preview.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)

        # comandos ~20% maior que a captura (6:5)
        top_cam.addWidget(cam_left_wrap, 6)
        top_cam.addWidget(self.cam_preview, 5)
        cl_cam.addLayout(top_cam, 1)

        self.mod2_tabs.addTab(tab_cam, "Câmera")

        # Câmera 2 removida — stubs para não quebrar referências antigas
        self.btn_cam2_preview = None
        self.btn_cam2_to_telao = None
        self.cam2_preview = None

        # ---- Aba Legenda / Aviso (estilo Cronômetro — projeção independente) ----
        tab_aviso = QWidget()
        tab_aviso.setObjectName("ytTab")
        av_l = QVBoxLayout(tab_aviso)
        av_l.setContentsMargins(8, 8, 8, 8)
        av_l.setSpacing(6)

        av_info = QLabel("Preview 16:9 à direita → depois envie ao telão (monitor externo).")
        av_info.setObjectName("mod2Text")
        av_info.setWordWrap(True)
        av_info.setStyleSheet("color:#AEB6C2; font-size:10px;")
        av_l.addWidget(av_info)

        av_top = QHBoxLayout()
        av_top.setSpacing(12)
        av_top.setAlignment(Qt.AlignTop)

        av_left = QFrame()
        av_left.setObjectName("cronoLeftPanel")
        av_left.setMinimumWidth(300)
        av_left.setMaximumWidth(720)
        av_left.setStyleSheet(
            "QFrame#cronoLeftPanel{background:#0E1218; border:1px solid #2A3848; border-radius:8px;}"
        )
        av_ll = QVBoxLayout(av_left)
        av_ll.setContentsMargins(10, 8, 10, 12)
        av_ll.setSpacing(6)

        self.edit_aviso = QTextEdit()
        self.edit_aviso.setPlaceholderText("Ex.: INTERVALO · 10 MINUTOS\nBOAS-VINDAS\n(Enter = nova linha)")
        self.edit_aviso.setMinimumHeight(90)
        self.edit_aviso.setStyleSheet(
            "QTextEdit{background:#121A24;color:#F0F0F0;border:1px solid #2A3544;"
            "border-radius:6px;padding:6px;font-size:13px;}"
        )
        av_ll.addWidget(self.edit_aviso)

        row_av1 = QHBoxLayout()
        self.chk_aviso_live = QCheckBox("Ao vivo no preview")
        self.chk_aviso_live.setChecked(True)
        self.chk_aviso_live.setToolTip("Atualiza o preview enquanto digita")
        row_av1.addWidget(self.chk_aviso_live)
        row_av1.addWidget(QLabel("Fonte"))
        self.spin_aviso_font = QSpinBox()
        self.spin_aviso_font.setRange(24, 900)
        self.spin_aviso_font.setValue(96)
        self.spin_aviso_font.setSuffix(" px")
        self.spin_aviso_font.setFixedWidth(90)
        row_av1.addWidget(self.spin_aviso_font)
        self.btn_aviso_color = QPushButton("Cor")
        self.btn_aviso_color.setFixedWidth(70)
        self.btn_aviso_color.setStyleSheet("background:#FFEE88; color:#111; font-weight:800;")
        row_av1.addWidget(self.btn_aviso_color)
        row_av1.addStretch(1)
        av_ll.addLayout(row_av1)

        row_av2 = QHBoxLayout()
        row_av2.addWidget(QLabel("Idioma"))
        self.combo_aviso_lang = QComboBox()
        for code, name in (
            ("pt", "Português"), ("en", "English"), ("es", "Español"),
            ("fr", "Français"), ("de", "Deutsch"), ("it", "Italiano"), ("zh", "中文"),
        ):
            self.combo_aviso_lang.addItem(name, code)
        row_av2.addWidget(self.combo_aviso_lang)
        self.combo_aviso_preset = QComboBox()
        self.combo_aviso_preset.setMinimumWidth(120)
        row_av2.addWidget(self.combo_aviso_preset, 1)
        av_ll.addLayout(row_av2)

        row_av2b = QHBoxLayout()
        self.btn_aviso_save_preset = QPushButton("Salvar frase")
        self.btn_aviso_use_preset = QPushButton("Usar")
        self.btn_aviso_del_preset = QPushButton("Apagar")
        row_av2b.addWidget(self.btn_aviso_save_preset)
        row_av2b.addWidget(self.btn_aviso_use_preset)
        row_av2b.addWidget(self.btn_aviso_del_preset)
        av_ll.addLayout(row_av2b)

        row_av3 = QHBoxLayout()
        row_av3.addWidget(QLabel("Saída"))
        self.combo_aviso_mon = QComboBox()
        self.combo_aviso_mon.setToolTip("Prioriza o telão (monitor externo). O PC do moderador não é o padrão.")
        row_av3.addWidget(self.combo_aviso_mon, 1)
        self.btn_aviso_refresh_mon = QPushButton("↻")
        self.btn_aviso_refresh_mon.setFixedWidth(32)
        row_av3.addWidget(self.btn_aviso_refresh_mon)
        av_ll.addLayout(row_av3)

        act_av = QHBoxLayout()
        self.btn_aviso_project = QPushButton("→ Telão aviso")
        self.btn_aviso_project.setObjectName("addBlue")
        self.btn_aviso_project.setFixedHeight(30)
        self.btn_aviso_project.setToolTip("Envia ao monitor externo / telão escolhido (não ao PC do moderador)")
        self.btn_aviso_hide = QPushButton("Ocultar")
        self.btn_aviso_blackout = QPushButton("Blackout")
        self.btn_aviso_blackout.setCheckable(True)
        self.btn_aviso_close = QPushButton("Fechar saída")
        act_av.addWidget(self.btn_aviso_project, 1)
        act_av.addWidget(self.btn_aviso_hide)
        act_av.addWidget(self.btn_aviso_blackout)
        act_av.addWidget(self.btn_aviso_close)
        av_ll.addLayout(act_av)

        self.lbl_aviso_status = QLabel("Preview pronto — projete no telão quando quiser")
        self.lbl_aviso_status.setStyleSheet("color:#AEB6C2; font-weight:700;")
        av_ll.addWidget(self.lbl_aviso_status)
        av_ll.addStretch(1)

        self.aviso_preview = AvisoPreviewCanvas(self)
        self.aviso_preview.setMinimumSize(320, 200)
        self.aviso_preview.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.aviso_preview.setStyleSheet("border:1px solid #2A3544; border-radius:6px; background:#0A0E14;")

        av_top.addWidget(av_left, 2)
        av_top.addWidget(self.aviso_preview, 3)
        av_l.addLayout(av_top, 1)


        self.mod2_tabs.addTab(tab_aviso, "Legenda / Aviso")

        # ---- Aba Assistente IA (Ollama local) ----
        tab_ia = QWidget()
        ia_l = QVBoxLayout(tab_ia)
        ia_l.setContentsMargins(10, 10, 10, 10)
        ia_l.setSpacing(8)
        ia_info = QLabel("Assistente de texto local (Ollama): avisos, legendas e roteiros")
        ia_info.setStyleSheet("color:#E8EEF6; font-weight:700;")
        ia_l.addWidget(ia_info)
        ia_model_row = QHBoxLayout()
        ia_model_row.addWidget(QLabel("Modelo:"))
        self.ia_model_input = QLineEdit("llama3.2")
        self.ia_model_input.setMaximumWidth(180)
        ia_model_row.addWidget(self.ia_model_input)
        ia_model_row.addStretch(1)
        ia_l.addLayout(ia_model_row)
        self.ia_prompt_input = QLineEdit()
        self.ia_prompt_input.setPlaceholderText("Ex: aviso de 2 linhas dizendo que o evento começa em 5 minutos")
        ia_l.addWidget(self.ia_prompt_input)
        ia_btn_row = QHBoxLayout()
        self.ia_gerar_btn = QPushButton("Gerar texto")
        ia_btn_row.addWidget(self.ia_gerar_btn)
        self.ia_copiar_btn = QPushButton("Copiar")
        ia_btn_row.addWidget(self.ia_copiar_btn)
        ia_btn_row.addStretch(1)
        ia_l.addLayout(ia_btn_row)
        self.ia_resultado_output = QTextEdit()
        self.ia_resultado_output.setReadOnly(True)
        self.ia_resultado_output.setMinimumHeight(80)
        ia_l.addWidget(self.ia_resultado_output, 1)
        self.ia_status_lbl = QLabel("Pronto")
        self.ia_status_lbl.setStyleSheet("color:#8E98A6; font-size:11px;")
        ia_l.addWidget(self.ia_status_lbl)
        self.mod2_tabs.addTab(tab_ia, "Assistente IA")
        self._ia_worker = None
        self.aviso_active = False
        self.aviso_text = ""
        self.aviso_font = 96
        self.aviso_color = "#FFEE88"
        self.aviso_lang = "pt"
        self.aviso_presets = {}
        self.aviso_outputs = {}
        self.aviso_blackout = False
        self.pos_aviso = (0.50, 0.42)
        try:
            self._aviso_presets_path = (
                Path.home() / "Documents" / "A_Media_Presenter" / "aviso_presets.json"
            )
        except Exception:
            self._aviso_presets_path = Path("aviso_presets.json")
        try:
            idx_inputs = self.mod2_tabs.indexOf(tab_inputs)
            if idx_inputs >= 0:
                self.mod2_tabs.removeTab(idx_inputs)
        except Exception:
            pass
        self.mod2_tabs.setVisible(False)
        self.studio_inputs_tabs = QTabWidget()
        self.studio_inputs_tabs.setObjectName("studioInputsTabs")
        self.studio_inputs_tabs.setDocumentMode(True)
        self.studio_inputs_tabs.setTabPosition(QTabWidget.North)
        self.studio_inputs_tabs.setMinimumHeight(150)
        self.studio_inputs_tabs.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.studio_inputs_tabs.addTab(tab_inputs, "INPUTS")
        m2l.addWidget(self.mod2_tabs, 0)
        m2l.addWidget(self.studio_inputs_tabs, 1)
        self._yt_worker = None

        # Player de música (independente do VLC)
        self.playlist_audios = []
        self.indice_audio_atual = -1
        self._music_seek_block = False
        self._music_playing = False
        self.player_musica = None
        self.audio_output_musica = None
        if QT_MM_OK:
            try:
                self.player_musica = QMediaPlayer(self)
                self.audio_output_musica = QAudioOutput(self)
                self.player_musica.setAudioOutput(self.audio_output_musica)
                self.audio_output_musica.setVolume(0.8)
                self._music_rms = 0.0
                self._music_vu_env = 0.0
                try:
                    self._music_setup_level_probe()
                except Exception:
                    pass
                self.player_musica.positionChanged.connect(self._music_pos_changed)
                self.player_musica.durationChanged.connect(self._music_dur_changed)
                self.player_musica.mediaStatusChanged.connect(self._music_status_changed)
                self.player_musica.playbackStateChanged.connect(self._music_state_changed)
            except Exception as e:
                print("[music]", e)
                self.player_musica = None
        self._music_vu_timer = QTimer(self)
        self._music_vu_timer.setInterval(50)
        self._music_vu_timer.timeout.connect(self._music_vu_tick)
        self._music_vu_timer.start()
        self._music_fade_timer = QTimer(self)
        self._music_fade_timer.setInterval(50)
        self._music_fade_timer.timeout.connect(self._music_fade_step)
        self._music_fade_steps = 0
        self._music_fade_i = 0
        self._music_fade_dir = 0  # -1 out, +1 in
        self._music_fade_target_idx = None
        self._music_base_vol = 0.8

        # Câmera / captura (Qt — preview; VLC — ao ir para PVW/PGM)
        self._camera = None
        self._cam_session = None
        self._cam_sink = None
        self._camera2 = None
        self._cam_session2 = None
        self._cam_sink2 = None
        self._cam_device_id = None
        self._cam_layout = "full"
        self.cam_scale = 1.0
        self.cam_pos_n = (0.5, 0.5)
        self.cam_shape = "full"
        self.cam2_scale = 1.0
        self.cam2_pos_n = (0.75, 0.75)
        self.cam2_shape = "full"
        self._cam2_last_frame = None
        self._cam2_to_telao = False
        self._cam2_blackout = False
        self._cam2_in_gain = 0.8
        self._camera_b = None
        self._cam_session_b = None
        self._cam_sink_b = None
        self._cam2_audio_src = None
        self._cam2_audio_sink = None
        self._cam2_audio_io = None
        self._cam2_audio_out_io = None
        self._cam2_audio_level = 0.0
        self.janelas_cam2_saida = {}
        self.cam_compose_mode = "c1"
        self._cam_last_frame = None
        self._cam_last_frame2 = None
        self._cam_compose_img = None
        self._cam_to_pvw = False
        self._cam_blackout = False
        self.janelas_cam_saida = {}
        self._cam_proj_active = False
        self._cam2_proj_active = False
        self.telao_cam_layer = None
        self.telao_cam_overlay = None
        self._cam_to_telao = False
        self._cam_in_gain = 0.8
        self._cam_muted = True  # inicia mudo; usuário desmuta manualmente
        self._cam2_muted = False
        self._cam_audio_src = None
        self._cam_audio_io = None
        self._cam_audio_level = 0.0
        self._cam_compose_dirty = False
        self._cam_compose_timer = QTimer(self)
        self._cam_compose_timer.setInterval(50)  # ~20 fps — fluido e leve
        self._cam_compose_timer.timeout.connect(self._cam_compose_tick)
        self._cam1_busy = False
        self._cam2_busy = False
        self._cam2_dirty = False
        self._cam_scene_dirty = False

        # Estado do cronômetro (módulo 3)
        self.total_seconds = 0
        self.crono_running = False
        self.crono_count_down = True          # regressiva (False = progressiva)
        self.crono_auto_expired = True        # tela TEMPO ESGOTADO ao zerar
        self.crono_expired_active = False
        self.crono_overtime_sec = 0           # segundos além do tempo (atraso)
        self.crono_cor = "#00FFCC"
        self.crono_color_idx = 0
        self.tam_fonte_crono = 140
        self.tam_fonte_relogio = 80
        self.pos_crono_n = (0.5, 0.50)  # centro real do quadro 16:9
        self.pos_rel_n = (0.5, 0.68)
        self.pos_cronometro = QPoint(960, 400)
        self.pos_relogio = QPoint(960, 620)
        self.saida_mostrar_cron = True
        self.saida_mostrar_rel = True
        self.overlay_mostrar_cron = True
        self.overlay_mostrar_rel = True
        self.pvw_overlay_crono = False
        self.pgm_overlay_crono = False
        self.telao_overlay_crono = False
        self._crono_snapshots = {}
        self.crono_output = None  # legado single
        self.janelas_crono_saida = {}  # monitor_idx -> CronoOutputWindow
        self.telao_crono_layer = None
        self.timer_crono = QTimer(self)
        self.timer_crono.setInterval(1000)
        self.timer_crono.timeout.connect(self.update_timer)
        self.timer_relogio = QTimer(self)
        self.timer_relogio.setInterval(1000)
        self.timer_relogio.timeout.connect(self.atualizar_relogio_mod)
        self.timer_relogio.start()
        # stubs para não quebrar conexões antigas de overlay
        self.btn_crono_overlay = None
        self.crono_overlay = None

        # Tema escuro FORÇADO no Módulo 2 (evita texto branco em fundo branco)
        _m2_css = """
            QFrame#mod2Zone, QWidget#ytTab {
                background-color: #1A1F2A;
                color: #E8EEF6;
            }
            QLabel, QLabel#mod2Text, QLabel#mod2Title {
                background: transparent;
                color: #E8EEF6;
            }
            QLineEdit#ytUrl, QLineEdit {
                background-color: #0F131A;
                color: #FFFFFF;
                border: 1px solid #4A5568;
                border-radius: 4px;
                padding: 6px 8px;
            }
            QListWidget#ytList, QListWidget {
                background-color: #0F131A;
                color: #E8EEF6;
                border: 1px solid #3A4555;
                border-radius: 4px;
            }
            QListWidget::item { color: #E8EEF6; }
            QListWidget::item:selected { background: #2A5080; color: #FFFFFF; }
            QCheckBox, QCheckBox#mod2Check {
                color: #E8EEF6;
                background: transparent;
            }
            QProgressBar {
                background-color: #0F131A;
                color: #FFFFFF;
                border: 1px solid #3A4555;
                border-radius: 3px;
                text-align: center;
            }
            QProgressBar::chunk { background-color: #3A8CFF; }
            QTabWidget::pane {
                background-color: #1A1F2A;
                border: 1px solid #3A4555;
            }
            QTabBar::tab {
                background-color: #252B38;
                color: #D0D8E4;
                padding: 6px 14px;
                border: 1px solid #3A4555;
            }
            QTabBar::tab:selected {
                background-color: #2A4060;
                color: #FFFFFF;
            }
            QPushButton {
                background-color: #2A3344;
                color: #FFFFFF;
                border: 1px solid #4A5568;
                border-radius: 4px;
                padding: 4px 10px;
            }
            QPushButton#addBlue {
                background-color: #1E6AD4;
                color: #FFFFFF;
                font-weight: 700;
            }
        """
        mod2.setStyleSheet(_m2_css)
        self.mod2_tabs.setStyleSheet(_m2_css)
        self.studio_inputs_tabs.setStyleSheet(_m2_css + "QTabBar::tab{min-width:110px;font-weight:800;}QTabWidget#studioInputsTabs{border:1px solid #263445;border-radius:6px;}")
        tab_yt.setStyleSheet(_m2_css)
        tab_crono.setStyleSheet(_m2_css)
        for w in (yt_info, self.yt_status, dl_lbl, self.yt_auto_play, tip):
            w.setStyleSheet("color: #E8EEF6; background: transparent;")
        self.yt_url.setStyleSheet(
            "background:#0F131A; color:#FFFFFF; border:1px solid #4A5568; "
            "border-radius:4px; padding:6px 8px;"
        )
        self.yt_list.setStyleSheet(
            "background:#0F131A; color:#E8EEF6; border:1px solid #3A4555; border-radius:4px;"
        )
        self.yt_progress.setStyleSheet(
            "QProgressBar{background:#0F131A;color:#FFF;border:1px solid #3A4555;text-align:center;}"
            "QProgressBar::chunk{background:#3A8CFF;}"
        )

        # Splitter vertical: Studio ↔ Módulo 2 (arrastar com o mouse)
        self.v_split = QSplitter(Qt.Vertical)
        self.v_split.setChildrenCollapsible(True)
        self.v_split.setHandleWidth(6)
        self.v_split.addWidget(studio)
        self.v_split.addWidget(mod2)
        self.v_split.setStretchFactor(0, 3)
        self.v_split.setStretchFactor(1, 2)
        self.v_split.setSizes([520, 320])
        self.v_split.splitterMoved.connect(self._on_splitter_moved)

        # Splitter horizontal: Playlist ↔ resto
        self.h_split = QSplitter(Qt.Horizontal)
        self.h_split.setChildrenCollapsible(True)
        self.h_split.setHandleWidth(6)
        self.h_split.addWidget(left)
        self.h_split.addWidget(self.v_split)
        self.h_split.setStretchFactor(0, 1)
        self.h_split.setStretchFactor(1, 4)
        self.h_split.setSizes([280, 1100])
        self.h_split.splitterMoved.connect(self._on_splitter_moved)

        outer.addWidget(self.h_split, 1)

        self._split_rebind_timer = QTimer(self)
        self._split_rebind_timer.setSingleShot(True)
        self._split_rebind_timer.timeout.connect(self._rebind_video_surfaces)

        self.output_window = OutputWindow()
        self.apply_style()

    def apply_style(self):
        self.setStyleSheet("""
            QWidget { color:#E8EBF0; font-family:"Segoe UI"; font-size:10pt; }
            QMainWindow { background:#0A0C10; }
            QFrame#leftPanel {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #161A22, stop:1 #10131A);
                border:1px solid #3A4555; border-radius:10px;
            }
            QLabel#panelTitle {
                font-size:13px; font-weight:900; color:#A8B4C4; letter-spacing:1px;
            }
            QFrame#header {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #1A1428, stop:1 #171A22);
                border:1px solid #4A3A6A; border-radius:8px;
            }
            QLabel#title {
                font-size:18px; font-weight:900; letter-spacing:1px; color:#FF9A3C;
            }
            QLabel#mode {
                color:#B388FF; font-size:9px; font-weight:600;
            }
            QLabel#offline { color:#F0A020; font-weight:800; }
            QFrame#deckBox, QFrame#deckBoxPvw, QFrame#deckBoxPgm {
                background: #1A1E24;
                border:1px solid #3A4555; border-radius:4px;
            }
            QFrame#pvwHeader {
                background: #E67E22;
                border: none;
            }
            QFrame#pgmHeader {
                background: #27AE60;
                border: none;
            }
            QLabel#headerFile {
                color: #FFFFFF; font-size: 11px; font-weight: 700;
                background: transparent;
            }
            QFrame#deckFoot {
                background: #2A3038;
                border-top: 1px solid #3A4555;
            }
            QPushButton#deckBtn {
                background: #3A4555; border:1px solid #555; border-radius:3px;
                padding: 2px 8px; font-weight: 700; font-size: 11px;
            }
            QPushButton#deckBtn:hover { background: #4A5568; }
            QFrame#centerCtrl {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #161A22, stop:1 #10141A);
                border:1px solid #3A4555; border-radius:10px;
            }
            QLabel#deckTitle { color:#4DB2FF; font-size:15px; font-weight:900; }
            QLabel#programTitle { color:#FF5A5A; font-size:15px; font-weight:900; }
            QLabel#fileLabel { color:#AEB6C2; font-size:9px; }
            QLabel#timeHud {
                background: #000000;
                color: #F2F5FA;
                font-size: 13px;
                font-weight: 800;
                font-family: "Consolas", "Segoe UI";
                padding: 2px 8px;
                border: none;
                min-width: 100%;
            }
            QPushButton {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #323A48, stop:1 #1E242E);
                border:1px solid #4A5568; border-radius:5px;
                padding:5px 8px; font-weight:800;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #3E4858, stop:1 #2A3140);
                border:1px solid #6A7A90;
            }
            QPushButton:pressed {
                background:#151A22; border:1px solid #00E5FF;
            }
            QPushButton#takeButton {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #E04040, stop:1 #9A1A1A);
                border:1px solid #FF6A6A; font-size:13px; font-weight:900;
            }
            QPushButton#cutButton {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #F0B040, stop:1 #B07010);
                border:1px solid #FFD070; color:#111; font-size:12px; font-weight:900;
            }
            QPushButton#ftbButton {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #4A4A4A, stop:1 #2A2A2A);
                border:1px solid #777; color:#E0E0E0; font-size:11px; font-weight:900;
            }
            QPushButton#cutButton, QPushButton#takeButton {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #4A4A4A, stop:1 #2A2A2A);
                border:1px solid #777; color:#E0E0E0; font-weight:900;
            }
            QPushButton#telaoBtnOff {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #4A4A4A, stop:1 #2A2A2A);
                border:1px solid #777; color:#E0E0E0; font-weight:900;
            }
            QPushButton#telaoBtnOn {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #2ECC71, stop:1 #1A8A4A);
                border:1px solid #5AE09A; color:#06140C; font-weight:900;
            }
            QPushButton#pptButtonOff {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #4A4A4A, stop:1 #2A2A2A);
                border:1px solid #777; color:#E0E0E0; font-weight:900;
            }
            QPushButton#pptButtonOn {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #2ECC71, stop:1 #1A8A4A);
                border:1px solid #5AE09A; color:#06140C; font-weight:900;
            }
            QPushButton#addBlue {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #3A8CFF, stop:1 #1550C0);
                border:1px solid #6AB0FF; color:#fff; font-weight:900;
            }
            QPushButton#addBlue:hover {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #5AA0FF, stop:1 #2060E0);
            }
            QPushButton#autorBtn {
                background: transparent; border:1px solid #7b2cbf; border-radius:4px;
                color:#b388ff; font-size:9px; font-weight:700; padding:2px 8px;
            }
            QPushButton#autorBtn:hover {
                background:#2A1A3A; border:1px solid #ff8c00; color:#ff8c00;
            }
            QListWidget#playlist {
                background:#0C0E12; border:1px solid #2D333C; border-radius:6px;
            }
            QListWidget#playlist::item {
                padding:4px; border-bottom:1px solid #1C2026;
            }
            QListWidget#playlist::item:selected {
                background:#1E2A3C; border-left:3px solid #4DB2FF;
            }
            QSlider::groove:horizontal {
                height:6px; background:#2A303C; border-radius:3px;
            }
            QSlider::handle:horizontal {
                width:12px; margin:-4px 0; border-radius:6px;
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #E8EEF6, stop:1 #A0AAB8);
                border:1px solid #FFF;
            }
            QComboBox, QSpinBox {
                background:#1E242E; border:1px solid #4A5568; border-radius:5px; padding:3px 6px;
            }
            QFrame#mod2Zone {
                background: #12161E;
                border: 1px solid #3A4555;
                border-radius: 8px;
                color: #E8EBF0;
            }
            QFrame#mod2Zone QLabel {
                color: #D0D6E0;
                background: transparent;
            }
            QFrame#mod2Zone QLineEdit {
                background: #1A1F28;
                color: #F0F3F8;
                border: 1px solid #3A4555;
                border-radius: 4px;
                padding: 4px 8px;
                selection-background-color: #3A8CFF;
            }
            QFrame#mod2Zone QListWidget {
                background: #0E1218;
                color: #E8EBF0;
                border: 1px solid #2A323C;
                border-radius: 4px;
            }
            QFrame#mod2Zone QListWidget::item:selected {
                background: #2A4060;
                color: #FFFFFF;
            }
            QFrame#mod2Zone QCheckBox {
                color: #D0D6E0;
            }
            QFrame#mod2Zone QProgressBar {
                background: #1A1F28;
                border: 1px solid #2A323C;
                border-radius: 3px;
                text-align: center;
                color: #E8EBF0;
            }
            QFrame#mod2Zone QProgressBar::chunk {
                background: #3A8CFF;
            }
            QSplitter::handle {
                background: #2A323C;
            }
            QSplitter::handle:horizontal { width: 8px; }
            QSplitter::handle:vertical { height: 8px; }
            QSplitter::handle:hover { background: #4A90D9; }
            QTabWidget#mod2Tabs::pane {
                border: 1px solid #2A323C;
                background: #12161E;
                color: #E8EBF0;
            }
            QTabWidget#mod2Tabs QWidget {
                background: #12161E;
                color: #E8EBF0;
            }
            QTabBar::tab {
                background: #1A1E26;
                color: #C8D0DC;
                padding: 6px 14px;
                border: 1px solid #2A323C;
            }
            QTabBar::tab:selected {
                background: #243044;
                color: #FFFFFF;
                border-bottom: 2px solid #3A8CFF;
            }
        """)
        # Botão + em azul
        try:
            self.add_btn.setObjectName("addBlue")
            self.add_btn.setStyle(self.add_btn.style())
        except Exception:
            pass
        # Reaplica tema do Módulo 2 (depois do stylesheet global)
        self._apply_mod2_theme()

    def _apply_mod2_theme(self):
        """Fundo escuro + texto claro no Módulo 2 (forçado em todos os filhos)."""
        bg = QColor("#1A1F2A")
        fg = QColor("#E8EEF6")
        base = QColor("#0F131A")
        sheet = """
            QFrame#mod2Zone, QWidget {
                background-color: #1A1F2A;
                color: #E8EEF6;
            }
            QLabel {
                background: transparent;
                color: #E8EEF6;
            }
            QCheckBox {
                background: transparent;
                color: #E8EEF6;
            }
            QLineEdit {
                background-color: #0F131A;
                color: #FFFFFF;
                border: 1px solid #5A6578;
                border-radius: 4px;
                padding: 6px 8px;
                selection-background-color: #3A8CFF;
            }
            QListWidget {
                background-color: #0F131A;
                color: #E8EEF6;
                border: 1px solid #3A4555;
                border-radius: 4px;
            }
            QListWidget::item { color: #E8EEF6; padding: 3px; }
            QListWidget::item:selected { background: #2A5080; color: #FFFFFF; }
            QProgressBar {
                background-color: #0F131A;
                color: #FFFFFF;
                border: 1px solid #3A4555;
                border-radius: 3px;
                text-align: center;
            }
            QProgressBar::chunk { background-color: #3A8CFF; }
            QTabWidget::pane {
                background-color: #1A1F2A;
                border: 1px solid #3A4555;
            }
            QTabBar::tab {
                background-color: #252B38;
                color: #D0D8E4;
                padding: 6px 14px;
                border: 1px solid #3A4555;
            }
            QTabBar::tab:selected {
                background-color: #2A4060;
                color: #FFFFFF;
            }
            QPushButton {
                background-color: #2A3344;
                color: #FFFFFF;
                border: 1px solid #4A5568;
                border-radius: 4px;
                padding: 4px 10px;
            }
            QPushButton#addBlue {
                background-color: #1E6AD4;
                color: #FFFFFF;
                font-weight: 700;
            }
        """
        zone = getattr(self, "mod2_zone", None)
        if zone is None:
            return
        zone.setAutoFillBackground(True)
        pal = zone.palette()
        for role, color in (
            (QPalette.Window, bg),
            (QPalette.WindowText, fg),
            (QPalette.Base, base),
            (QPalette.Text, fg),
            (QPalette.Button, QColor("#2A3344")),
            (QPalette.ButtonText, QColor("#FFFFFF")),
            (QPalette.PlaceholderText, QColor("#8A93A3")),
        ):
            pal.setColor(role, color)
        zone.setPalette(pal)
        zone.setStyleSheet(sheet)
        # propaga para abas e filhos conhecidos
        for w in zone.findChildren(QWidget):
            try:
                w.setAutoFillBackground(True)
                w.setPalette(pal)
            except Exception:
                pass
        tabs = getattr(self, "mod2_tabs", None)
        if tabs is not None:
            tabs.setStyleSheet(sheet)
        for name in ("yt_url", "yt_status", "yt_list", "yt_progress", "yt_auto_play"):
            w = getattr(self, name, None)
            if w is None:
                continue
            try:
                w.setPalette(pal)
                if name == "yt_url":
                    w.setStyleSheet(
                        "background-color:#0F131A; color:#FFFFFF;"
                        "border:1px solid #5A6578; border-radius:4px; padding:6px 8px;"
                    )
                elif name == "yt_list":
                    w.setStyleSheet(
                        "QListWidget{background:#0F131A;color:#E8EEF6;border:1px solid #3A4555;}"
                        "QListWidget::item{color:#E8EEF6;}"
                        "QListWidget::item:selected{background:#2A5080;color:#FFF;}"
                    )
                elif name == "yt_progress":
                    w.setStyleSheet(
                        "QProgressBar{background:#0F131A;color:#FFF;border:1px solid #3A4555;text-align:center;}"
                        "QProgressBar::chunk{background:#3A8CFF;}"
                    )
                else:
                    w.setStyleSheet("background:transparent; color:#E8EEF6;")
            except Exception:
                pass

    def _connect(self):
        self.add_btn.clicked.connect(self.add_videos)
        self.remove_btn.clicked.connect(self.remove_selected)
        self.clear_btn.clicked.connect(self.clear_playlist)
        self.clr_pvw_btn.clicked.connect(self.clear_pvw)
        self.clr_pgm_btn.clicked.connect(self.clear_pgm)
        self.save_btn.clicked.connect(self.save_playlist)
        self.load_btn.clicked.connect(self.load_playlist)
        self.playlist.itemClicked.connect(self.on_playlist_clicked)
        # Inputs (vMix-style) — isolado da playlist
        try:
            self.inputs_add_btn.clicked.connect(self.inputs_add)
            self.inputs_rm_btn.clicked.connect(self.inputs_remove)
            self.inputs_to_pvw_btn.clicked.connect(self.inputs_send_to_pvw)
            self.inputs_to_pgm_btn.clicked.connect(self.inputs_send_to_pgm)
            self.inputs_arm_btn.clicked.connect(self.inputs_arm_selected)
            self.inputs_list.itemClicked.connect(self.inputs_on_clicked)
            self.inputs_list.itemDoubleClicked.connect(lambda it: self._inputs_ensure_motor().to_pvw(it.data(Qt.UserRole + 1), arm=True) if it else None)
        except Exception as e:
            print("[inputs connect]", e)
        try:
            self._inputs_setup_shortcuts()
        except Exception as e:
            print("[inputs shortcuts]", e)
        try:
            self.inputs_list.model().rowsMoved.connect(self._inputs_on_rows_moved)
        except Exception:
            pass
        try:
            self.inputs_list.installEventFilter(self)
        except Exception:
            pass
        try:
            self.playlist.itemActivated.connect(self.on_playlist_clicked)
        except Exception:
            pass
        self.playlist.setContextMenuPolicy(Qt.CustomContextMenu)
        self.playlist.customContextMenuRequested.connect(self.playlist_context_menu)
        self.take_btn.clicked.connect(self.take)
        self.cut_btn.clicked.connect(self.cut)
        try:
            self.fader_slider.sliderPressed.connect(self._fader_slider_pressed)
            self.fader_slider.valueChanged.connect(self._fader_slider_moved)
            self.fader_slider.sliderReleased.connect(self._fader_slider_released)
        except Exception as e:
            print("[fader connect]", e)
        self.modo_ppt_btn.toggled.connect(self.toggle_modo_ppt)
        self.ftb_btn.clicked.connect(self.fade_to_black)
        self.pvw_play_btn.clicked.connect(self.play_pvw)
        self.pvw_restart_btn.clicked.connect(self.restart_pvw)
        self.pgm_restart_btn.clicked.connect(self.restart_pgm)
        self.pvw_pause_btn.clicked.connect(self.pause_pvw)
        self.pvw_stop_btn.clicked.connect(self.stop_pvw)
        self.pvw_vol.valueChanged.connect(self.set_pvw_volume)
        self.pvw_mute_btn.toggled.connect(self.toggle_pvw_mute)
        try:
            self.pvw_pfl_btn.toggled.connect(self.toggle_pvw_pfl)
        except Exception:
            pass
        self._wire_volume_handle_color(self.pvw_vol)
        self._wire_volume_handle_color(self.pgm_vol)
        # Módulo 2 — só download (sem API)
        self.yt_dl_btn.clicked.connect(self.start_yt_download)
        self.yt_cancel_btn.clicked.connect(self.cancel_yt_download)
        self.yt_open_folder_btn.clicked.connect(self.open_downloads_folder)
        self.yt_list.itemClicked.connect(self.yt_list_project)
        self.yt_list.itemDoubleClicked.connect(self.yt_list_project)
        try:
            QTimer.singleShot(400, self.refresh_downloads_list_from_disk)
        except Exception:
            pass
        self.yt_url.returnPressed.connect(self.start_yt_download)
        # Módulo 3 — Cronômetro
        self.btn_crono_play.clicked.connect(self.crono_iniciar)
        self.btn_crono_pause.clicked.connect(self.crono_pausar)
        self.btn_crono_reset.clicked.connect(self.crono_zerar)
        try:
            self.cb_crono_regressiva.toggled.connect(self._on_crono_mode_flags)
            self.cb_crono_expired.toggled.connect(self._on_crono_mode_flags)
            self.btn_crono_force_expired.clicked.connect(self.force_crono_expired_screen)
            self.btn_crono_clear_expired.clicked.connect(self.clear_crono_expired_screen)
        except Exception:
            pass
        self.btn_crono_monitor.clicked.connect(self.projetar_crono_monitores)
        self.cb_show_cron.toggled.connect(self._sync_crono_flags)
        self.cb_show_rel.toggled.connect(self._sync_crono_flags)
        if getattr(self, "cb_crono_transparent", None) is not None:
            self.cb_crono_transparent.toggled.connect(self._on_crono_transparent)
        self.btn_crono_fechar.toggled.connect(self.toggle_crono_blackout)
        self.combo_crono_modo.currentIndexChanged.connect(self._on_crono_modo_changed)
        self.btn_crono_cor.clicked.connect(self.ciclo_cor_crono)
        self.btn_crono_centro.clicked.connect(self.centralizar_crono)
        self.spin_fonte_crono.valueChanged.connect(self._on_fonte_crono)
        self.spin_fonte_rel.valueChanged.connect(self._on_fonte_rel)
        # Músicas
        self.btn_music_add.clicked.connect(self.music_add_files)
        self.btn_music_remove.clicked.connect(self.music_remove)
        self.btn_music_clear.clicked.connect(self.music_clear)
        self.btn_music_play.clicked.connect(self.music_toggle_play)
        self.btn_music_stop.clicked.connect(self.music_stop)
        self.btn_music_prev.clicked.connect(self.music_prev)
        self.btn_music_next.clicked.connect(self.music_next)
        self.btn_music_mute.toggled.connect(self.music_mute)
        self.slider_music_vol.valueChanged.connect(self.music_set_volume)
        self.slider_music.sliderPressed.connect(lambda: setattr(self, "_music_seek_block", True))
        self.slider_music.sliderReleased.connect(self.music_seek_release)
        self.music_list.itemDoubleClicked.connect(self.music_play_item)
        self.music_list.itemClicked.connect(self.music_select_item)
        # Câmera
        self.btn_cam_refresh.clicked.connect(self.cam_refresh_devices)
        self.btn_cam_preview.toggled.connect(self.cam_toggle_preview)
        try:
            self.btn_cam_image.clicked.connect(self._cam_pick_still_image)
            self.btn_cam_clear_image.clicked.connect(self._cam_clear_still_image)
            self.btn_cam_bg.clicked.connect(self._cam_pick_bg_color)
        except Exception as e:
            print("[cam still wire]", e)
        self.btn_cam_to_telao.toggled.connect(self.cam_toggle_telao)
        self.slider_cam_in_vol.valueChanged.connect(self._cam_in_vol_changed)
        self.btn_cam_mute.toggled.connect(self._cam_mute_toggled)
        self.btn_cam_project.clicked.connect(self.cam_project_monitors)
        try:
            self.combo_cam_modo.currentIndexChanged.connect(self._on_cam_modo_changed)
        except Exception:
            pass
        self.btn_cam_blackout.toggled.connect(self.cam_toggle_blackout)
        try:
            self.btn_cam_panic.clicked.connect(self.cam_panic_reset)
        except Exception:
            pass
        self.combo_camera.currentIndexChanged.connect(self._cam_on_video_changed)
        self.combo_cam_compose.currentIndexChanged.connect(self._cam_compose_changed)
        self.combo_cam_shape.currentIndexChanged.connect(self._cam_shape_changed)
        QTimer.singleShot(400, self.cam_refresh_devices)
        self.pgm_play_btn.clicked.connect(self.play_pgm)
        self.pgm_pause_btn.clicked.connect(self.pause_pgm)
        self.stop_btn.clicked.connect(self.stop_all)
        self.pgm_vol.valueChanged.connect(self.set_pgm_volume)
        self.pgm_mute_btn.toggled.connect(self.toggle_pgm_mute)
        # aplica estado inicial dos mutes (PVW começa mudo)
        try:
            self.toggle_pvw_mute(self.pvw_mute_btn.isChecked())
            self.toggle_pgm_mute(self.pgm_mute_btn.isChecked())
        except Exception:
            pass
        # prev/next/±10s removidos a pedido do usuário
        self.slider.sliderMoved.connect(self.seek_pgm)
        self.slider.sliderPressed.connect(self._on_pgm_slider_pressed)
        self.slider.sliderReleased.connect(self._seek_pgm_release)
        self.slider_pvw.sliderMoved.connect(self.seek_pvw)
        self.slider_pvw.sliderPressed.connect(lambda: setattr(self, "_seeking_pvw", True))
        self.slider_pvw.sliderReleased.connect(self._seek_pvw_release)
        # IN/OUT UI removida
        self.auto_next_cb.toggled.connect(lambda v: setattr(self, "auto_next", v))
        self.loop_cb.toggled.connect(lambda v: setattr(self, "loop_current", v))
        self.output_button.clicked.connect(self.toggle_output)
        try:
            self.audio_device_combo.currentIndexChanged.connect(self._on_audio_device_changed)
        except Exception:
            pass
        self.aspect_combo.currentIndexChanged.connect(lambda *_: self._on_aspect_combo_changed())
        # rate_combo removido da UI
        self.autor_btn.clicked.connect(self.mostrar_autor)
                # Legenda / Aviso (projeção independente)
        try:
            self.edit_aviso.textChanged.connect(self._aviso_live_text)
            self.chk_aviso_live.toggled.connect(lambda *_: self._aviso_live_text())
            self.spin_aviso_font.valueChanged.connect(self._aviso_live_font)
            self.btn_aviso_color.clicked.connect(self._aviso_pick_color)
            self.combo_aviso_lang.currentIndexChanged.connect(self._on_aviso_lang_changed)
            self.btn_aviso_save_preset.clicked.connect(self._aviso_save_preset)
            self.btn_aviso_use_preset.clicked.connect(self._aviso_load_preset)
            self.btn_aviso_del_preset.clicked.connect(self._aviso_del_preset)
            self.btn_aviso_refresh_mon.clicked.connect(self._aviso_refresh_monitors)
            self.btn_aviso_project.clicked.connect(self._aviso_send_telao)
            self.btn_aviso_hide.clicked.connect(self._aviso_hide)
            self.btn_aviso_blackout.toggled.connect(self._aviso_toggle_blackout)
            self.btn_aviso_close.clicked.connect(self._aviso_close_outputs)
            self._aviso_refresh_monitors()
            self._aviso_load_presets_file()
        except Exception as e:
            print("[aviso wire]", e)
        try:
            self.ia_gerar_btn.clicked.connect(self.disparar_ia_local)
            self.ia_prompt_input.returnPressed.connect(self.disparar_ia_local)
            self.ia_copiar_btn.clicked.connect(self._ia_copiar)
        except Exception as e:
            print("[ia wire]", e)
        self.pvw_surface.doubleClicked.connect(self.toggle_pvw_fullscreen)
        self.pgm_surface.doubleClicked.connect(self.toggle_pgm_fullscreen)

    def disparar_ia_local(self):
        """Inicia o pedido ao Ollama em segundo plano."""
        try:
            if self._ia_worker is not None and self._ia_worker.isRunning():
                return
            prompt = self.ia_prompt_input.text().strip()
            if not prompt:
                return
            modelo = self.ia_model_input.text().strip() or "llama3.2"
            self.ia_gerar_btn.setEnabled(False)
            self.ia_status_lbl.setText("Gerando... aguarde")
            self.ia_resultado_output.clear()
            self._ia_worker = OllamaAssistenteWorker(prompt, modelo, self)
            self._ia_worker.resposta_pronta.connect(self._on_ia_sucesso)
            self._ia_worker.falhou.connect(self._on_ia_falha)
            self._ia_worker.start()
        except Exception as e:
            print("[ia] disparar:", e)
            self.ia_gerar_btn.setEnabled(True)

    def _on_ia_sucesso(self, texto):
        self.ia_gerar_btn.setEnabled(True)
        self.ia_status_lbl.setText("Concluído")
        self.ia_resultado_output.setPlainText(str(texto))

    def _on_ia_falha(self, msg):
        self.ia_gerar_btn.setEnabled(True)
        self.ia_status_lbl.setText("Falhou")
        QMessageBox.warning(self, "Erro na IA local", str(msg))

    def _ia_copiar(self):
        try:
            QApplication.clipboard().setText(self.ia_resultado_output.toPlainText())
            self.ia_status_lbl.setText("Texto copiado")
        except Exception as e:
            print("[ia] copiar:", e)

    def _shortcuts(self):
        """Atalhos em ApplicationShortcut: funcionam mesmo com foco no embed MPV."""
        def _guarded(seq, slot):
            """Tecla sem modificador não rouba digitação em campo de texto/modal."""
            if "+" in seq or seq == "F11":
                return slot
            def run():
                try:
                    if QApplication.activeModalWidget() is not None:
                        return
                    w = QApplication.focusWidget()
                    if isinstance(w, (QLineEdit, QTextEdit, QSpinBox)):
                        return
                    # spinbox embute um lineEdit interno
                    if w is not None and isinstance(w.parentWidget(), QSpinBox):
                        return
                except Exception:
                    pass
                slot()
            return run

        def _sc(seq, slot):
            slot = _guarded(seq, slot)
            s = QShortcut(QKeySequence(seq), self)
            try:
                s.setContext(Qt.ApplicationShortcut)
            except Exception:
                try:
                    s.setContext(Qt.WindowShortcut)
                except Exception:
                    pass
            s.activated.connect(slot)
            return s

        self._shortcut_objs = []
        pairs = [
            ("Space", self.toggle_pgm_play_pause),
            ("Enter", self._shortcut_take_or_pvw),
            ("Return", self._shortcut_take_or_pvw),
            ("C", self.cut),
            ("P", lambda: self.modo_ppt_btn.toggle()),
            ("B", self.fade_to_black),
            ("F11", self.toggle_pgm_fullscreen),
            ("Escape", self._esc_global),
            ("Ctrl+O", self.add_videos),
            ("Ctrl+S", self.save_playlist),
            ("Ctrl+L", self.load_playlist),
            ("Left", lambda: self._nav_key(-1)),
            ("Right", lambda: self._nav_key(1)),
            ("Up", lambda: self._nav_key(-1)),
            ("Down", lambda: self._nav_key(1)),
            ("PageUp", lambda: self._nav_key(-1)),
            ("PageDown", lambda: self._nav_key(1)),
            ("Delete", self.remove_selected),
            ("Backspace", self.remove_selected),
            ("Ctrl+Shift+Space", self.crono_toggle_play),
            ("Ctrl+Shift+R", self.crono_zerar),
        ]
        for seq, slot in pairs:
            try:
                self._shortcut_objs.append(_sc(seq, slot))
            except Exception as e:
                print("[shortcut]", seq, e)

    def _schedule_video_rebind(self, delay_ms=120):
        """Agenda rebind das superfícies VLC após eventos de janela/splitter."""
        if hasattr(self, "_split_rebind_timer"):
            self._split_rebind_timer.start(max(40, int(delay_ms)))

    def _on_splitter_moved(self, *args):
        """Só no fim do arraste — rebind suave, sem força."""
        self._schedule_video_rebind(450)


    def _apply_responsive_layout(self, force=False):
        """Adapta splitters à área útil da tela (qualquer resolução / DPI)."""
        try:
            scr = self.screen() or QGuiApplication.primaryScreen()
            ag = scr.availableGeometry() if scr else None
            ww = max(640, int(self.width() or (ag.width() if ag else 1280)))
            hh = max(480, int(self.height() or (ag.height() if ag else 720)))
            # em telas baixas, dá mais espaço ao studio (PVW/PGM)
            if hh < 700:
                v_top, v_bot = 0.70, 0.30
            elif hh < 800:
                v_top, v_bot = 0.66, 0.34
            elif hh < 1080:
                v_top, v_bot = 0.62, 0.38
            else:
                v_top, v_bot = 0.58, 0.42
            # playlist mais estreita em telas estreitas
            if ww < 1366:
                h_left, h_right = 0.20, 0.80
            else:
                h_left, h_right = 0.18, 0.82
            if hasattr(self, "h_split") and self.h_split is not None:
                self.h_split.setSizes([int(ww * h_left), int(ww * h_right)])
            if hasattr(self, "v_split") and self.v_split is not None:
                self.v_split.setSizes([int(hh * v_top), int(hh * v_bot)])
            # força layout dos decks de vídeo
            for aspect in (getattr(self, "pvw_aspect", None), getattr(self, "pgm_aspect", None)):
                if aspect is not None:
                    try:
                        aspect._layout_child(defer_video=False)
                    except Exception:
                        pass
        except Exception as e:
            print("[responsive]", e)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Durante arraste puro da janela (move), ignore — evita piscar PGM
        if getattr(self, "_window_moving", False):
            old = getattr(self, "_last_win_size", None)
            now = (self.width(), self.height())
            if old is not None and old == now:
                return
        self._last_win_size = (self.width(), self.height())
        try:
            if not hasattr(self, "_elastic_resize_timer"):
                self._elastic_resize_timer = QTimer(self)
                self._elastic_resize_timer.setSingleShot(True)
                self._elastic_resize_timer.timeout.connect(self._on_elastic_resize)
            # Debounce maior: só no fim do redimensionamento
            self._elastic_resize_timer.start(220)
        except Exception:
            pass

    def _on_elastic_resize(self):
        """Após redimensionar de verdade (não ao só mover a janela)."""
        if getattr(self, "_window_moving", False):
            return
        try:
            try:
                eng = getattr(self, "_crossfade_engine", None)
                if eng is not None:
                    eng._resize_labels()
            except Exception:
                pass
            for aspect in (getattr(self, "pvw_aspect", None), getattr(self, "pgm_aspect", None)):
                if aspect is not None:
                    aspect._layout_child(defer_video=False)
        except Exception:
            pass
        try:
            self._schedule_video_rebind(180)
        except Exception:
            pass
        for name in ("crono_preview", "cam_preview", "cam2_preview"):
            w = getattr(self, name, None)
            if w is not None:
                try:
                    w.update()
                except Exception:
                    pass

    def showEvent(self, event):
        super().showEvent(event)
        self._schedule_video_rebind(300)

    def moveEvent(self, event):
        super().moveEvent(event)
        # Arrastar a janela NÃO deve rebindar VLC nem cobrir o PGM (só muda posição na tela)
        self._window_moving = True
        if not hasattr(self, "_move_end_timer"):
            self._move_end_timer = QTimer(self)
            self._move_end_timer.setSingleShot(True)
            self._move_end_timer.timeout.connect(self._on_window_move_end)
        self._move_end_timer.start(200)

    def _on_window_move_end(self):
        self._window_moving = False
        # Sem rebind: hwnd do VLC continua válido após move puro

    def changeEvent(self, event):
        super().changeEvent(event)
        try:
            from PySide6.QtCore import QEvent
            if event.type() in (QEvent.WindowStateChange, QEvent.ScreenChangeInternal):
                self._schedule_video_rebind(350)
        except Exception:
            pass

    def _rebind_video_surfaces(self):
        """Só ajusta geometria dos frames — NÃO recria players MPV (sem freeze/piscar)."""
        for aspect in (
            getattr(self, "pvw_aspect", None),
            getattr(self, "pgm_aspect", None),
        ):
            if aspect is None:
                continue
            try:
                aspect._layout_child(defer_video=False)
            except Exception:
                pass
        try:
            ow = getattr(self, "output_window", None)
            if ow is not None and ow.isVisible():
                ow.aspect._layout_child(defer_video=False)
        except Exception:
            pass
        for surf in (getattr(self, "pvw_surface", None), getattr(self, "pgm_surface", None)):
            if surf is None:
                continue
            try:
                surf.update()
            except Exception:
                pass

    def update_deck_borders(self):
        # Só atualiza stylesheet quando o estado muda (evita custo a cada tick do PGM)
        live = bool(
            self.pgm_path and self.pgm.is_playing() and not self.ftb_running
        )
        prev = getattr(self, "_pgm_border_live", None)
        if prev is live:
            return
        self._pgm_border_live = live
        if live:
            self.pgm_box.setStyleSheet(
                "QFrame#deckBoxPgm{background:#1A1E24;border:2px solid #E74C3C;border-radius:4px;}"
            )
        else:
            self.pgm_box.setStyleSheet("")
        self.pvw_box.setStyleSheet("")


    # =========================================================================
    # INPUTS — motor próprio (InputsMotor) · tiles · sem tocar Playlist/PPT
    # =========================================================================

    def _inputs_mime_paths(self):
        paths = []
        for it in self.inputs_list.selectedItems() or []:
            p = it.data(Qt.UserRole)
            if p:
                paths.append(str(p))
        if not paths:
            it = self.inputs_list.currentItem()
            if it is not None:
                p = it.data(Qt.UserRole)
                if p:
                    paths.append(str(p))
        return paths

    def _inputs_ensure_motor(self):
        if getattr(self, "_inputs_motor", None) is None:
            self._inputs_motor = InputsMotor()
            self._inputs_motor.bind(
                on_pvw=self._inputs_bridge_to_pvw,
                on_pgm=self._inputs_bridge_to_pgm,
                on_changed=self._inputs_rebuild_tiles,
            )
        return self._inputs_motor

    def _inputs_setup_shortcuts(self):
        if getattr(self, "_inputs_shortcut_objs", None):
            return
        self._inputs_shortcut_objs = []
        def _sc(seq, slot):
            s = QShortcut(QKeySequence(seq), self)
            try:
                s.setContext(Qt.ApplicationShortcut)
            except Exception:
                pass
            s.activated.connect(slot)
            self._inputs_shortcut_objs.append(s)
        for n in range(1, 10):
            _sc(f"Ctrl+{n}", lambda n=n: self._inputs_ensure_motor().to_pvw(n, arm=True))
            _sc(f"Ctrl+Shift+{n}", lambda n=n: self._inputs_ensure_motor().to_pgm(n))

    def _inputs_placeholder_icon(self, kind, num):
        """Box visual 120x90 (proporção de tile vMix)."""
        w, h = 120, 90
        pix = QPixmap(w, h)
        pix.fill(QColor(18, 24, 34))
        painter = QPainter(pix)
        try:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(QPen(QColor(50, 64, 82), 2))
            painter.setBrush(QColor(28, 36, 50))
            painter.drawRoundedRect(1, 1, w - 2, h - 2, 6, 6)
            # barra superior
            painter.fillRect(0, 0, w, 22, QColor(12, 16, 24, 220))
            painter.setPen(QColor(240, 160, 48))
            f = QFont()
            f.setBold(True)
            f.setPointSize(10)
            painter.setFont(f)
            painter.drawText(6, 16, "Input %d" % int(num))
            # tipo no centro
            painter.setPen(QColor(160, 175, 195))
            f2 = QFont()
            f2.setPointSize(11)
            f2.setBold(True)
            painter.setFont(f2)
            label = {"video": "VIDEO", "image": "IMAGE", "pdf": "PDF", "slide": "SLIDE"}.get(kind, "MEDIA")
            painter.drawText(pix.rect().adjusted(0, 10, 0, 0), Qt.AlignCenter, label)
        finally:
            painter.end()
        return QIcon(pix)

    def _inputs_rebuild_tiles(self):
        """Grade de boxes com formato individual (SRC/WS/4:3) por Input."""
        motor = self._inputs_ensure_motor()
        try:
            # ListMode + widgets: cada tile é um InputTileWidget independente
            self.inputs_list.setViewMode(QListWidget.IconMode)
            self.inputs_list.setFlow(QListView.LeftToRight)
            self.inputs_list.setWrapping(True)
            self.inputs_list.setResizeMode(QListWidget.Adjust)
            self.inputs_list.setMovement(QListWidget.Static)
            self.inputs_list.setIconSize(QSize(1, 1))
            self.inputs_list.setGridSize(QSize(152, 168))
            self.inputs_list.setSpacing(6)
            self.inputs_list.setUniformItemSizes(True)
            self.inputs_list.setWordWrap(False)
        except Exception:
            pass
        self.inputs_list.blockSignals(True)
        try:
            self.inputs_list.clear()
            for s in motor.slots:
                num = int(s.get("num", 0) or 0)
                path = str(s.get("path", "") or "")
                name = str(s.get("name", "") or Path(path).name)
                kind = str(s.get("kind", "") or "")
                aspect = str(s.get("aspect") or "source")
                it = QListWidgetItem()
                it.setData(Qt.UserRole, path)
                it.setData(Qt.UserRole + 1, num)
                it.setData(Qt.UserRole + 3, aspect)
                it.setSizeHint(QSize(148, 162))
                tip_parts = [
                    "Input %d" % num,
                    path,
                    "Formato: %s" % aspect,
                    "Ctrl+%d PVW | Ctrl+Shift+%d PGM" % (num, num),
                    "SRC / WS / 4:3 = formato desta mídia",
                ]
                if s.get("armed"):
                    tip_parts.append("[ARMED]")
                it.setToolTip(chr(10).join(tip_parts))
                self.inputs_list.addItem(it)
                try:
                    it.setIcon(QIcon())
                    it.setText("")
                except Exception:
                    pass
                tile = InputTileWidget(self, num, path, name, kind, aspect=aspect)
                self.inputs_list.setItemWidget(it, tile)
                try:
                    self._inputs_fill_thumb(it, path, kind, num, tile=tile)
                except Exception:
                    pass
        finally:
            self.inputs_list.blockSignals(False)
        n = motor.count()
        try:
            self.inputs_status.setText(("%d input(s)" % n) if n else "")
        except Exception:
            pass
        try:
            self.inputs_list.viewport().update()
            self.inputs_list.update()
        except Exception:
            pass


    def _inputs_compose_tile_pixmap(self, base_pix, num, vu_level=None, has_audio=None):
        """Capa + faixa Input N + VU opcional."""
        w, h = 120, 90
        if base_pix is not None and not base_pix.isNull():
            thumb = base_pix.scaled(w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            if thumb.width() > w or thumb.height() > h:
                x = max(0, (thumb.width() - w) // 2)
                y = max(0, (thumb.height() - h) // 2)
                thumb = thumb.copy(x, y, w, h)
        else:
            thumb = QPixmap(w, h)
            thumb.fill(QColor(28, 36, 50))
        pix = thumb.copy()
        painter = QPainter(pix)
        try:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.fillRect(0, 0, w, 20, QColor(0, 0, 0, 180))
            painter.setPen(QColor(240, 160, 48))
            f = QFont()
            f.setBold(True)
            f.setPointSize(9)
            painter.setFont(f)
            painter.drawText(4, 14, "Input %d" % int(num))
            if has_audio:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(70, 200, 120, 220))
                painter.drawEllipse(w - 14, 4, 10, 10)
            if vu_level is not None:
                level = max(0.0, min(1.0, float(vu_level)))
                bar_h = 8
                painter.fillRect(0, h - bar_h - 2, w, bar_h + 2, QColor(0, 0, 0, 160))
                nseg = 8
                gap = 2
                seg_w = max(2, (w - 6 - gap * (nseg - 1)) // nseg)
                lit = int(round(level * nseg))
                for i in range(nseg):
                    x = 3 + i * (seg_w + gap)
                    if i < lit:
                        if i >= nseg - 2:
                            col = QColor(220, 60, 50)
                        elif i >= nseg - 4:
                            col = QColor(230, 180, 40)
                        else:
                            col = QColor(40, 200, 90)
                    else:
                        col = QColor(40, 50, 60)
                    painter.fillRect(x, h - bar_h, seg_w, bar_h - 1, col)
        finally:
            painter.end()
        return pix

    def _inputs_fill_thumb(self, item, path, kind, num, tile=None):
        """Capa real no box — gerada no ThumbWorker, aplicada via sinal."""
        try:
            self._ensure_thumb_worker().enqueue({
                "type": "input", "path": path,
                "kind": kind or media_kind(path),
                "item": item, "num": num, "tile": tile,
            })
        except Exception as e:
            print("[inputs thumb]", e)

    def _inputs_on_rows_moved(self, *args):
        try:
            paths = []
            for i in range(self.inputs_list.count()):
                it = self.inputs_list.item(i)
                if it is not None:
                    paths.append(it.data(Qt.UserRole))
            motor = self._inputs_ensure_motor()
            motor.reorder_by_paths(paths)
            for i in range(self.inputs_list.count()):
                it = self.inputs_list.item(i)
                if it is None:
                    continue
                num = i + 1
                it.setData(Qt.UserRole + 1, num)
                path = it.data(Qt.UserRole)
                name = Path(str(path)).name if path else ""
                short = name if len(name) <= 16 else (name[:14] + "..")
                it.setText("Input %d" % num + chr(10) + short)
                base = it.data(Qt.UserRole + 2)
                if base is not None and hasattr(base, "isNull") and not base.isNull():
                    it.setIcon(QIcon(self._inputs_compose_tile_pixmap(base, num, has_audio=True)))
            for i, s in enumerate(motor.slots):
                s["num"] = i + 1
            self.inputs_status.setText("%d input(s) · ordem atualizada" % motor.count())
            # tiles guardam num/path próprios: reconstruir p/ não aplicar formato no input errado
            self._inputs_rebuild_tiles()
        except Exception as e:
            print("[inputs reorder]", e)

    def _inputs_apply_responsive_grid(self):
        try:
            vw = max(160, int(self.inputs_list.viewport().width()))
        except Exception:
            return
        # tiles com botões de formato (SRC/WS/4:3) — altura fixa ~162
        cols = max(2, min(6, vw // 150))
        tile_w = max(140, min(160, (vw - 24) // cols))
        grid_h = 168
        try:
            self.inputs_list.setIconSize(QSize(1, 1))
            self.inputs_list.setGridSize(QSize(tile_w + 8, grid_h))
        except Exception:
            pass

    def _inputs_update_vu_badges(self):
        try:
            if not hasattr(self, "inputs_list") or self.inputs_list.count() <= 0:
                return
            active = set()
            for ref in (getattr(self, "pvw_path", None), getattr(self, "pgm_path", None)):
                if ref:
                    active.add(str(ref))
            level = 0.0
            try:
                if (
                    self.pgm_kind in ("video", "audio")
                    and self.pgm.is_playing()
                    and self.pgm_path
                    and self._path_has_native_audio(self.pgm_path, self.pgm)
                    and not self.pgm_mute_btn.isChecked()
                ):
                    peak = self._read_deck_audio_level(self.pgm)
                    vol = self.pgm_vol.value() / 100.0
                    if peak is not None:
                        level = max(0.0, min(1.0, float(peak) * (0.35 + 0.65 * vol)))
                    else:
                        level = 0.0
            except Exception:
                level = 0.0
            for i in range(self.inputs_list.count()):
                it = self.inputs_list.item(i)
                if it is None:
                    continue
                path = str(it.data(Qt.UserRole) or "")
                base = it.data(Qt.UserRole + 2)
                num = it.data(Qt.UserRole + 1) or (i + 1)
                if base is None or (hasattr(base, "isNull") and base.isNull()):
                    continue
                wdg = self.inputs_list.itemWidget(it)
                if wdg is not None:
                    continue
                has_a = self._path_has_native_audio(path, None) if path else False
                if path in active and has_a and level > 0.02:
                    tile = self._inputs_compose_tile_pixmap(base, num, vu_level=level, has_audio=True)
                else:
                    tile = self._inputs_compose_tile_pixmap(base, num, vu_level=None, has_audio=has_a)
                it.setIcon(QIcon(tile))
        except Exception:
            pass


    def _inputs_bridge_to_pvw(self, path, arm=False, num=0):
        """Ponte InputsMotor → apresentação (só PVW)."""
        with MotorGuard("inputs-bridge:pvw"):
            aspect = "source"
            try:
                aspect = self._inputs_ensure_motor().aspect_of(num)
            except Exception:
                aspect = "source"
            self.load_pvw(path)
            try:
                if media_kind(path) == "video":
                    # pré-buffer no PVW antes de ir ao ar (arquivos grandes)
                    self.pvw.warm_buffer(min_secs=2.5)
            except Exception as e:
                print("[inputs warm]", e)
            self._inputs_schedule_format("pvw", aspect)
            if arm:
                def _arm():
                    try:
                        if media_kind(path) == "video":
                            try:
                                self.pvw.pause()
                            except Exception as e:
                                print("[pvw pause]", e)
                            try:
                                if hasattr(self.pvw, "show_first_frame"):
                                    self.pvw.show_first_frame(at_ms=0)
                            except Exception:
                                pass
                            try:
                                self._pvw_force_pause()
                            except Exception:
                                pass
                        self.pvw_state.setText(f"PVW: ARM Input {num} · {Path(path).name}")
                        self.inputs_status.setText(f"ARM Input {num} · {aspect}")
                    except Exception as e:
                        print("[inputs arm]", e)
                QTimer.singleShot(70, _arm)
                QTimer.singleShot(200, _arm)
            else:
                self.inputs_status.setText(f"PVW ← Input {num} · {aspect}")

    def _inputs_bridge_to_pgm(self, path, num=0):
        """Ponte InputsMotor → PGM (CUT). TELÃO só se já aberto."""
        self._fader_cancel_if_active()
        with MotorGuard("inputs-bridge:pgm"):
            aspect = "source"
            try:
                aspect = self._inputs_ensure_motor().aspect_of(num)
            except Exception:
                aspect = "source"
            try:
                self.load_pvw(path)
            except Exception as e:
                print("[shortcut load pvw]", e)
            try:
                self._do_cut(path)
            except Exception as e:
                print("[inputs→pgm]", e)
            self._inputs_schedule_format("pgm", aspect)
            try:
                if self._telao_is_open():
                    self._inputs_schedule_format("output", aspect)
            except Exception as e:
                print("[StudioWindow._inputs_bridge_to_pgm]", e)
            self.inputs_status.setText(f"PGM ← Input {num} · {aspect}")

    def _set_media_format(self, path, mode):
        """Grava formato por path (playlist + inputs).

        PDF/PPT multi-página: ao mudar uma página, TODAS as páginas do mesmo
        arquivo recebem o mesmo formato (SRC/WS/4:3).
        """
        path = str(path or "")
        if not path:
            return
        m = str(mode or "source").lower().strip()
        if m in ("original", "nativo", "src"):
            m = "source"
        if m in ("preencher", "fill", "cover"):
            m = "stretch"
        if m not in ("source", "fit", "stretch", "widescreen", "normal", "anamorphic"):
            m = "source"
        if not hasattr(self, "_media_formats") or self._media_formats is None:
            self._media_formats = {}

        base, _page = split_media_ref(path)
        try:
            kind = media_kind(path)
        except Exception:
            kind = "unknown"

        # alvos: path único, ou todas as páginas do mesmo PDF/PPT
        targets = [path]
        multi = kind in ("pdf", "slide") or ("#" in path)
        if multi and base:
            targets = []
            seen = set()
            try:
                for i in range(self.playlist.count()):
                    it = self.playlist.item(i)
                    if it is None:
                        continue
                    p = str(it.data(Qt.UserRole) or "")
                    if not p:
                        continue
                    b, _ = split_media_ref(p)
                    try:
                        same = os.path.normcase(os.path.abspath(b)) == os.path.normcase(os.path.abspath(base))
                    except Exception:
                        same = (b == base)
                    if same and p not in seen:
                        targets.append(p)
                        seen.add(p)
            except Exception:
                targets = [path]
            if path not in seen:
                targets.append(path)
            # chave do arquivo base (páginas futuras herdam)
            try:
                self._media_formats[base] = m
            except Exception as e:
                print("[StudioWindow._set_media_format]", e)

        for p in targets:
            self._media_formats[p] = m
            try:
                motor = getattr(self, "_inputs_motor", None)
                if motor is not None:
                    for s in motor.slots:
                        if str(s.get("path") or "") == p:
                            s["aspect"] = m
            except Exception as e:
                print("[StudioWindow._set_media_format]", e)
            try:
                for i in range(self.playlist.count()):
                    it = self.playlist.item(i)
                    if it is None:
                        continue
                    if str(it.data(Qt.UserRole) or "") != p:
                        continue
                    it.setData(Qt.UserRole + 4, m)
                    w = self.playlist.itemWidget(it)
                    if w is not None and hasattr(w, "set_aspect"):
                        w.set_aspect(m)
            except Exception as e:
                print("[StudioWindow._set_media_format]", e)

        # se a mídia/página atual (ou irmã) está no ar, reaplica
        try:
            cur_paths = set(targets)
            if getattr(self, "pvw_path", None) in cur_paths:
                self._inputs_schedule_format("pvw", m)
            if getattr(self, "pgm_path", None) in cur_paths:
                self._inputs_schedule_format("pgm", m)
                if self._telao_is_open():
                    self._inputs_schedule_format("output", m)
        except Exception as e:
            print("[StudioWindow._set_media_format]", e)

    def _media_format_of(self, path):
        """Formato da mídia/página (path ou path#n).

        Em PDF/PPT: se a página não tiver formato próprio, herda o do arquivo base.
        """
        path = str(path or "")
        if not path:
            return "source"
        try:
            if getattr(self, "_media_formats", None) and path in self._media_formats:
                return str(self._media_formats[path] or "source")
        except Exception:
            pass
        try:
            base, _ = split_media_ref(path)
            if base and base != path and getattr(self, "_media_formats", None):
                if base in self._media_formats:
                    return str(self._media_formats[base] or "source")
        except Exception:
            pass
        try:
            for i in range(self.playlist.count()):
                it = self.playlist.item(i)
                if it and str(it.data(Qt.UserRole) or "") == path:
                    m = it.data(Qt.UserRole + 4)
                    if m:
                        return str(m)
        except Exception:
            pass
        try:
            motor = getattr(self, "_inputs_motor", None)
            if motor is not None:
                for s in motor.slots:
                    if str(s.get("path") or "") == path:
                        return str(s.get("aspect") or "source")
        except Exception:
            pass
        return "source"

    def _format_pixmap_for_mode(self, pix, mode):
        """Ajusta still (foto/PDF/slide página) ao formato SRC/WS/4:3."""
        try:
            if pix is None or pix.isNull():
                return pix
            mode = str(mode or "source").lower().strip()
            if mode in ("source", "fit"):
                return pix
            if mode == "stretch":
                return pix
            w, h = int(pix.width()), int(pix.height())
            if w < 2 or h < 2:
                return pix
            if mode in ("widescreen", "anamorphic"):
                th = max(1, int(round(w * 9 / 16)))
                return pix.scaled(w, th, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            if mode == "normal":
                th = max(1, int(round(w * 3 / 4)))
                return pix.scaled(w, th, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        except Exception as e:
            print("[format pixmap]", e)
        return pix

    def _inputs_schedule_format(self, role, mode):
        """Aplica formato do Input com atraso (após load). Só aspect."""
        mode = str(mode or "source")
        for ms in (90, 280, 480):
            try:
                QTimer.singleShot(ms, lambda r=role, m=mode: self._inputs_apply_media_format(r, m))
            except Exception as e:
                log_rate_limited("StudioWindow._inputs_schedule_format", e)

    def _inputs_apply_media_format(self, role, mode):
        """Source/Fit/Preencher/Widescreen/Normal/Anamorphic num deck.

        Isolado: não altera aspect_combo global, PgmTelaoMotor, PFL nem playlist.
        role: 'pvw' | 'pgm' | 'output'
        """
        mode = str(mode or "source").lower().strip()
        if mode in ("original", "nativo", "src"):
            mode = "source"
        if mode in ("preencher", "fill", "cover"):
            mode = "stretch"
        still_mode = "stretch" if mode == "stretch" else "fit"
        try:
            if role == "pvw":
                deck, box = self.pvw, self.pvw_aspect
            elif role == "pgm":
                deck, box = self.pgm, self.pgm_aspect
            elif role == "output":
                deck = self.output
                box = getattr(self.output_window, "aspect", None)
            else:
                return
        except Exception as e:
            print(f"[inputs format resolve {role}]", e)
            return
        try:
            if box is not None and getattr(box, "_mode", "") == "still":
                path_now = None
                try:
                    if role == "pvw":
                        path_now = getattr(self, "pvw_path", None)
                    elif role in ("pgm", "output"):
                        path_now = getattr(self, "pgm_path", None)
                except Exception:
                    path_now = None
                if path_now and media_kind(path_now) in ("image", "pdf", "slide"):
                    try:
                        mw = 1920 if role != "pvw" else 1280
                        pix = self._still_pixmap_for(path_now, max_w=mw)
                        pix = self._format_pixmap_for_mode(pix, mode)
                        if pix is not None and not pix.isNull():
                            box.set_still_mode(still_mode)
                            box.show_still(pix)
                        else:
                            box.set_still_mode(still_mode)
                            box._layout_child(defer_video=False)
                    except Exception as e:
                        print(f"[inputs format still reload {role}]", e)
                        box.set_still_mode(still_mode)
                        try:
                            box._layout_child(defer_video=False)
                        except Exception as e:
                            print("[StudioWindow._inputs_apply_media_format]", e)
                else:
                    box.set_still_mode(still_mode)
                    try:
                        box._layout_child(defer_video=False)
                    except Exception as e:
                        print("[StudioWindow._inputs_apply_media_format]", e)
        except Exception as e:
            print(f"[inputs format still {role}]", e)
        try:
            if deck is None:
                return
            w = h = 0
            try:
                if box is not None:
                    g = box.geometry()
                    w, h = max(2, int(g.width())), max(2, int(g.height()))
            except Exception as e:
                print("[StudioWindow._inputs_apply_media_format]", e)
            if (w < 2 or h < 2) and role == "output":
                try:
                    g = self.output_window.geometry()
                    w, h = max(64, int(g.width())), max(64, int(g.height()))
                except Exception:
                    w, h = 1920, 1080
            deck.set_aspect(mode, w, h)
        except Exception as e:
            print(f"[inputs format video {role}]", e)

    def _inputs_on_aspect_combo(self, *_):
        """Combo Fmt removido — use botões do tile."""
        return


    def _inputs_sync_aspect_combo_from_selection(self, num=None):
        """Combo Fmt removido."""
        return


    def inputs_add(self):
        """Adiciona arquivos aos tiles Inputs (não engole erro em silêncio)."""
        try:
            paths, _ = QFileDialog.getOpenFileNames(
                self,
                "Adicionar Inputs (vídeo e foto)",
                str(Path.home()),
                "Vídeo / Foto (*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.mpg *.mpeg *.wmv *.flv "
                "*.jpg *.jpeg *.png *.bmp *.webp *.gif *.tif *.tiff);;"
                "Vídeo (*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.mpg *.mpeg *.wmv *.flv);;"
                "Imagem (*.jpg *.jpeg *.png *.bmp *.webp *.gif *.tif *.tiff);;"
                "Todos (*.*)",
            )
        except Exception as e:
            print("[inputs_add dialog]", e)
            try:
                self.inputs_status.setText(f"Erro ao abrir diálogo: {e}")
            except Exception:
                pass
            return
        if not paths:
            try:
                self.inputs_status.setText("Nenhum arquivo escolhido")
            except Exception:
                pass
            return
        try:
            motor = self._inputs_ensure_motor()
            n = motor.add_paths(list(paths))
            # reforço visual mesmo se on_changed falhar
            try:
                self._inputs_rebuild_tiles()
            except Exception as e:
                print("[inputs rebuild]", e)
            try:
                if n:
                    self.inputs_status.setText(f"+{n} input(s) · total {motor.count()}")
                    # seleciona o último
                    if self.inputs_list.count() > 0:
                        self.inputs_list.setCurrentRow(self.inputs_list.count() - 1)
                else:
                    self.inputs_status.setText(
                        "Nada adicionado (arquivo inválido, vazio ou já na lista)"
                    )
            except Exception:
                pass
            print(f"[inputs_add] added={n} total={motor.count()} paths={paths!r}")
        except Exception as e:
            print("[inputs_add]", e)
            import traceback
            traceback.print_exc()
            try:
                self.inputs_status.setText(f"Falha ao adicionar: {e}")
            except Exception:
                pass

    def inputs_remove(self):
        with MotorGuard("inputs:remove"):
            it = self.inputs_list.currentItem()
            if it is None:
                return
            num = it.data(Qt.UserRole + 1)
            self._inputs_ensure_motor().remove_num(num)

    def inputs_on_clicked(self, item):
        if item is None:
            return
        num = item.data(Qt.UserRole + 1)
        if num:
            try:
                self._inputs_sync_aspect_combo_from_selection(int(num))
            except Exception:
                pass
            self._inputs_ensure_motor().to_pvw(int(num), arm=False)

    def inputs_send_to_pvw(self):
        it = self.inputs_list.currentItem()
        if not it:
            return
        num = it.data(Qt.UserRole + 1)
        if num:
            self._inputs_ensure_motor().to_pvw(int(num), arm=False)

    def inputs_arm_selected(self):
        it = self.inputs_list.currentItem()
        if not it:
            return
        num = it.data(Qt.UserRole + 1)
        if num:
            self._inputs_ensure_motor().to_pvw(int(num), arm=True)

    def inputs_send_to_pgm(self):
        it = self.inputs_list.currentItem()
        if not it:
            return
        num = it.data(Qt.UserRole + 1)
        if num:
            self._inputs_ensure_motor().to_pgm(int(num))

    def on_playlist_clicked(self, item):
        path = item.data(Qt.UserRole)
        if not path:
            return
        try:
            row = int(self.playlist.row(item))
        except Exception:
            row = int(self.playlist.currentRow())

        # --- Modo PPT: IMEDIATO — reinicia no slide clicado (sem debounce) ---
        if bool(getattr(self, "modo_ppt", False)) or (
            hasattr(self, "modo_ppt_btn") and self.modo_ppt_btn.isChecked()
        ):
            self.modo_ppt = True  # sincroniza flag com o botão
            self._ppt_anchor_row = row
            self._ppt_anchor_fresh = True
            self._ppt_pending_start_row = row
            try:
                self.playlist.setCurrentRow(row)
            except Exception:
                pass
            with MotorGuard("ppt:mouse-start"):
                self._ppt_go_to_row(row, path, force_hard=True)
            return

        # --- Studio: debounce → só PVW ---
        self._pvw_debounce_path = path
        self._pvw_debounce_row = row
        if not hasattr(self, "_pvw_debounce_timer") or self._pvw_debounce_timer is None:
            self._pvw_debounce_timer = QTimer(self)
            self._pvw_debounce_timer.setSingleShot(True)
            self._pvw_debounce_timer.timeout.connect(self._flush_pvw_debounce)
        self._pvw_debounce_timer.start(50)

    def _flush_pvw_debounce(self):
        """Clique na playlist:
        - Studio: só PVW (prévia) — nunca PGM.
        - Modo PPT: reinicia a sequência a partir do slide clicado
          (esse slide vai ao PGM; o próximo fica no PVW).
          TELÃO só se Fullscreen já estiver aberto.
        """
        path = getattr(self, "_pvw_debounce_path", None)
        row = int(getattr(self, "_pvw_debounce_row", -1) or -1)
        self._pvw_debounce_path = None
        if not path:
            return
        try:
            if row >= 0:
                self.playlist.setCurrentRow(row)
                try:
                    self.playlist.scrollToItem(self.playlist.item(row))
                except Exception:
                    pass
        except Exception:
            pass

        if row >= 0:
            self._ppt_anchor_row = row
            self._ppt_anchor_fresh = True
            self._ppt_pending_start_row = row  # ponto de partida da sequência

        # --- Modo PPT: reinicia apresentação no slide escolhido ---
        if getattr(self, "modo_ppt", False) and row >= 0 and path:
            with MotorGuard("ppt:click-start"):
                self._ppt_go_to_row(row, path)
            return

        # --- Studio: somente prévia no PVW ---
        with MotorGuard("studio:playlist-click-pvw"):
            self.load_pvw(path)


    def _ppt_jump_to_row(self, row, path=None):
        """Só PVW + âncora (não envia ao PGM/TELÃO)."""
        n = self.playlist.count()
        if n <= 0:
            return
        if row is None or row < 0:
            row = max(0, self.playlist.currentRow())
        row = max(0, min(n - 1, int(row)))
        if path is None:
            try:
                path = self.playlist.item(row).data(Qt.UserRole)
            except Exception:
                path = None
        if not path:
            return
        try:
            self.playlist.setCurrentRow(row)
        except Exception:
            pass
        self._ppt_anchor_row = row
        self._ppt_anchor_fresh = True
        self.load_pvw(path)


    def on_rate_changed(self, text):
        try:
            rate = float(text.replace("x", ""))
            self.current_rate = rate
            self.pgm.set_rate(rate)
            self.output.set_rate(rate)
        except Exception as e:
            print("[pgm rate]", e)

    def _wire_volume_handle_color(self, slider):
        """Handle do volume fica azul enquanto arrasta; volta ao normal ao soltar."""
        normal = """
            QSlider::groove:horizontal { height:5px; background:#303640; border-radius:2px; }
            QSlider::handle:horizontal {
                width:12px; margin:-4px 0; border-radius:6px;
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #E8EEF6, stop:1 #A0AAB8);
                border:1px solid #FFF;
            }
        """
        active = """
            QSlider::groove:horizontal { height:5px; background:#303640; border-radius:2px; }
            QSlider::handle:horizontal {
                width:12px; margin:-4px 0; border-radius:6px;
                background: #3A8CFF; border:1px solid #6AB0FF;
            }
        """
        slider.setStyleSheet(normal)
        slider.sliderPressed.connect(lambda: slider.setStyleSheet(active))
        slider.sliderReleased.connect(lambda: slider.setStyleSheet(normal))

    def toggle_pvw_mute(self, checked):
        """checked=True → mudo (salvo). PFL ativo sobrescreve na saída."""
        try:
            muted = bool(checked)
            if muted:
                self.pvw_mute_btn.setText("🔇")
                self.pvw_mute_btn.setStyleSheet(
                    "background:#B32626;color:white;border-radius:4px;font-weight:700;"
                )
            else:
                self.pvw_mute_btn.setText("🔊")
                self.pvw_mute_btn.setStyleSheet("")
            self._apply_pvw_monitor_audio()
            QTimer.singleShot(50, self._apply_pvw_monitor_audio)
        except Exception as e:
            print("[pvw mute]", e)

    def toggle_pvw_pfl(self, checked):
        """PFL — pré-escuta isolada do PVW.

        Só afeta o áudio do deck PVW. Não mexe em PGM, TELÃO, sync nem aspect.
        TELÃO já é no_audio; este botão nunca roteia som para lá.
        """
        try:
            self._pvw_pfl = bool(checked)
            if checked:
                self.pvw_pfl_btn.setText("PFL")
                self.pvw_pfl_btn.setStyleSheet(
                    "background:#1B6B3A;color:#E8FFE8;border:1px solid #3DDA7A;"
                    "border-radius:4px;font-weight:800;"
                )
                self.pvw_pfl_btn.setToolTip(
                    "PFL ON — ouvindo o PVW\n"
                    "Clique para desligar a pré-escuta.\n"
                    "Áudio do PGM/TELÃO não é alterado."
                )
            else:
                self.pvw_pfl_btn.setText("PFL")
                self.pvw_pfl_btn.setStyleSheet("")
                self.pvw_pfl_btn.setToolTip(
                    "PFL (Pre-Fader Listen)\n"
                    "Pré-escuta o áudio do vídeo no PVW.\n"
                    "Não sai no TELÃO · não altera o áudio do PGM."
                )
            self._apply_pvw_monitor_audio()
            QTimer.singleShot(50, self._apply_pvw_monitor_audio)
            QTimer.singleShot(150, self._apply_pvw_monitor_audio)
        except Exception as e:
            print("[pvw pfl]", e)

    def _apply_pvw_monitor_audio(self):
        """Aplica mute/volume do PVW respeitando PFL.

        PFL ON  → força áudio do PVW (monitor local).
        PFL OFF → respeita o botão mute do PVW.
        Nunca toca em self.pgm / self.output.
        """
        try:
            if getattr(self, "pvw", None) is None:
                return
            pfl = bool(getattr(self, "_pvw_pfl", False))
            try:
                if hasattr(self, "pvw_pfl_btn") and self.pvw_pfl_btn is not None:
                    pfl = bool(self.pvw_pfl_btn.isChecked())
                    self._pvw_pfl = pfl
            except Exception:
                pass
            user_muted = True
            try:
                user_muted = bool(self.pvw_mute_btn.isChecked())
            except Exception:
                user_muted = True
            vol = 70
            try:
                vol = int(self.pvw_vol.value())
            except Exception:
                pass
            if pfl:
                # pré-escuta: ouve o PVW mesmo se mute estiver marcado
                self.pvw.set_muted(False)
                self.pvw.set_volume(vol)
            else:
                self.pvw.set_muted(user_muted)
                if not user_muted:
                    self.pvw.set_volume(vol)
        except Exception as e:
            print("[pvw monitor audio]", e)


    def toggle_pgm_mute(self, checked):
        """checked=True → mudo."""
        try:
            muted = bool(checked)
            self.pgm.set_muted(muted)
            if muted:
                self.pgm_mute_btn.setText("🔇")
                self.pgm_mute_btn.setStyleSheet(
                    "background:#B32626;color:white;border-radius:4px;font-weight:700;"
                )
            else:
                self.pgm_mute_btn.setText("🔊")
                self.pgm_mute_btn.setStyleSheet("")
                self.pgm.set_volume(self.pgm_vol.value())
            QTimer.singleShot(50, lambda: self.pgm.set_muted(muted))
            if not muted:
                QTimer.singleShot(60, lambda: self.pgm.set_volume(self.pgm_vol.value()))
        except Exception as e:
            print("[pgm mute]", e)

    def _reapply_deck_mutes(self):
        """Garante mute/volume coerente com os botões após load/play/CUT."""
        try:
            muted_p = bool(self.pvw_mute_btn.isChecked())
            self.pvw.set_muted(muted_p)
            if not muted_p:
                self.pvw.set_volume(self.pvw_vol.value())
        except Exception:
            pass
        try:
            muted_g = bool(self.pgm_mute_btn.isChecked())
            self.pgm.set_muted(muted_g)
            if not muted_g:
                self.pgm.set_volume(self.pgm_vol.value())
        except Exception:
            pass

    def _get_marks(self, path):
        if path not in self.media_marks:
            self.media_marks[path] = {"in": None, "out": None}
        return self.media_marks[path]

    def set_in_point(self):
        path = self.pgm_path or self.pvw_path
        if not path:
            return
        t = self.pgm.time() if self.pgm_path else self.pvw.time()
        marks = self._get_marks(path)
        if marks.get("out") is not None and t >= marks["out"]:
            marks["out"] = None  # in >= out pularia o vídeo na hora
        marks["in"] = t
        self._update_marks_labels(path)
        self.mark_dirty()

    def set_out_point(self):
        path = self.pgm_path or self.pvw_path
        if not path:
            return
        t = self.pgm.time() if self.pgm_path else self.pvw.time()
        marks = self._get_marks(path)
        if marks.get("in") is not None and t <= marks["in"]:
            marks["in"] = None
        marks["out"] = t
        self._update_marks_labels(path)
        self.mark_dirty()

    def clear_marks(self):
        path = self.pgm_path or self.pvw_path
        if not path:
            return
        self.media_marks[path] = {"in": None, "out": None}
        self._update_marks_labels(path)
        self.mark_dirty()

    def _update_marks_labels(self, path):
        if self.in_label is None:
            return
        marks = self._get_marks(path)
        self.in_label.setText(
            f"IN: {self.format_time(marks['in']) if marks['in'] is not None else '--:--'}"
        )
        self.out_label.setText(
            f"OUT: {self.format_time(marks['out']) if marks['out'] is not None else '--:--'}"
        )

    def _apply_in_point(self, path):
        marks = self._get_marks(path)
        if marks["in"] is not None:
            self.pgm.set_time(marks["in"])
            self.output.set_time(marks["in"])

    def _populate_monitors(self):
        # preserva escolhas do operador entre refreshes (plugar cabo etc.)
        _prev_telao = self.monitor_combo.currentData() if self.monitor_combo.count() else None
        _prev_cam = None
        _cc = getattr(self, "combo_cam_monitor", None)
        if _cc is not None and _cc.count():
            _prev_cam = _cc.currentData()
        _prev_crono = None
        _co = getattr(self, "combo_saida_crono", None)
        if _co is not None and _co.count():
            _prev_crono = _co.currentData()
        _prev_cam_list = None
        _lc = getattr(self, "lista_cam_monitores", None)
        if _lc is not None and _lc.count():
            _prev_cam_list = {_lc.item(r).data(Qt.UserRole)
                              for r in range(_lc.count())
                              if _lc.item(r).checkState() == Qt.Checked}
        _prev_crono_list = None
        _lo = getattr(self, "lista_saida_crono", None)
        if _lo is not None and _lo.count():
            _prev_crono_list = {_lo.item(r).data(Qt.UserRole)
                                for r in range(_lo.count())
                                if _lo.item(r).checkState() == Qt.Checked}
        self.monitor_combo.clear()
        screens = QGuiApplication.screens()
        primary = QGuiApplication.primaryScreen()
        preferred = 0
        self.monitor_combo.addItem("Todos (exceto moderador)", "todos")
        for i, s in enumerate(screens):
            name = s.name() or f"Monitor {i+1}"
            tag = " (MODERADOR — não usar)" if s == primary else " (Telão)"
            self.monitor_combo.addItem(f"{i+1}: {name}{tag}", i)
            if s != primary and preferred == 0 and len(screens) > 1:
                preferred = i
        # índice 0 = Todos; monitores começam em 1
        _restored = False
        if _prev_telao is not None:
            for i in range(self.monitor_combo.count()):
                if self.monitor_combo.itemData(i) == _prev_telao:
                    self.monitor_combo.setCurrentIndex(i)
                    _restored = True
                    break
        if not _restored:
            if len(screens) > 1:
                self.monitor_combo.setCurrentIndex(1 + preferred)
            else:
                self.monitor_combo.setCurrentIndex(1 if self.monitor_combo.count() > 1 else 0)
        try:
            self.fill_audio_devices()
        except Exception as e:
            print("[StudioWindow._populate_monitors]", e)
        # monitores câmera
        ccombo = getattr(self, "combo_cam_monitor", None)
        if ccombo is not None:
            ccombo.clear()
            screens = QGuiApplication.screens()
            for i, s in enumerate(screens):
                name = s.name() or f"Monitor {i+1}"
                primary = " [moderador]" if s == QGuiApplication.primaryScreen() else ""
                ccombo.addItem(f"{i+1}: {name}{primary}", i)
            if _prev_cam is not None and 0 <= int(_prev_cam) < ccombo.count():
                ccombo.setCurrentIndex(int(_prev_cam))
            elif len(screens) > 1:
                ccombo.setCurrentIndex(1)
        lista_c = getattr(self, "lista_cam_monitores", None)
        if lista_c is not None:
            lista_c.clear()
            screens = QGuiApplication.screens()
            primary = QGuiApplication.primaryScreen()
            for i, s in enumerate(screens):
                name = s.name() or f"Monitor {i+1}"
                tag = " [moderador]" if s == primary else ""
                it = QListWidgetItem(f"{i+1}: {name}{tag}")
                it.setData(Qt.UserRole, i)
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
                if _prev_cam_list is not None:
                    it.setCheckState(Qt.Checked if i in _prev_cam_list else Qt.Unchecked)
                else:
                    # não marca o moderador por padrão
                    it.setCheckState(Qt.Unchecked if s == primary else Qt.Checked)
                lista_c.addItem(it)
        # Módulo 3 — monitores do cronômetro (independente do TELÃO)
        combo = getattr(self, "combo_saida_crono", None)
        lista = getattr(self, "lista_saida_crono", None)
        if combo is not None:
            combo.clear()
            for i, s in enumerate(screens):
                name = s.name() or f"Monitor {i+1}"
                primary = " [principal]" if s == QGuiApplication.primaryScreen() else ""
                combo.addItem(f"{i+1}: {name}{primary}", i)
            if _prev_crono is not None and 0 <= int(_prev_crono) < combo.count():
                combo.setCurrentIndex(int(_prev_crono))
            elif len(screens) > 1:
                combo.setCurrentIndex(1)
        if lista is not None:
            lista.clear()
            for i, s in enumerate(screens):
                name = s.name() or f"Monitor {i+1}"
                primary = " [principal]" if s == QGuiApplication.primaryScreen() else ""
                it = QListWidgetItem(f"{i+1}: {name}{primary}")
                it.setData(Qt.UserRole, i)
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
                if _prev_crono_list is not None:
                    it.setCheckState(Qt.Checked if i in _prev_crono_list else Qt.Unchecked)
                elif s != QGuiApplication.primaryScreen():
                    # marca secundários por padrão no conjunto
                    it.setCheckState(Qt.Checked)
                else:
                    it.setCheckState(Qt.Unchecked)
                lista.addItem(it)

    def move_telao_to_selected(self):
        data = self.monitor_combo.currentData()
        if data is None:
            return
        if data == "todos":
            self._open_telao_all_monitors()
        else:
            self._close_extra_telao_windows()
            self.output_window.move_to_screen(int(data), fullscreen=True)
            self.output_state.setText(f"TELÃO: Monitor {int(data)+1}")
        self.output_button.setText("Fullscreen")
        self.output_button.setObjectName("telaoBtnOn")
        self.output_button.setStyle(self.output_button.style())
        QTimer.singleShot(120, self.apply_telao_aspect)

    # ------------------------------------------------------------
    # Áudio PGM (combo) + TELÃO em todos os monitores + overlay Cam
    # (métodos chamados pela UI; implementados na v2.1.0)
    # ------------------------------------------------------------
    def fill_audio_devices(self):
        """Popula o combo de saída de áudio do PGM (preserva a escolha)."""
        combo = getattr(self, "audio_device_combo", None)
        if combo is None:
            return
        prev = combo.currentData() if combo.count() else None
        combo.blockSignals(True)
        try:
            combo.clear()
            combo.addItem("Automático (padrão do sistema)", "auto")
            if QT_MM_OK and QMediaDevices is not None:
                for dev in QMediaDevices.audioOutputs():
                    try:
                        raw = dev.id()
                        dev_id = bytes(raw).decode("utf-8", "ignore") if isinstance(raw, (bytes, bytearray)) else str(raw)
                    except Exception:
                        dev_id = ""
                    # MPV/WASAPI: "wasapi/{endpoint-id}"; sem id utilizável, fica no auto
                    data = ("wasapi/" + dev_id) if dev_id.startswith("{") else "auto"
                    combo.addItem(dev.description() or "Saída de áudio", data)
            if prev is not None:
                for i in range(combo.count()):
                    if combo.itemData(i) == prev:
                        combo.setCurrentIndex(i)
                        break
        finally:
            combo.blockSignals(False)

    def _on_audio_device_changed(self, *_args):
        try:
            data = self.audio_device_combo.currentData() or "auto"
        except Exception:
            data = "auto"
        try:
            if getattr(self, "pgm", None) is not None:
                self.pgm.set_audio_device(data)
            print("[audio pgm] dispositivo:", self.audio_device_combo.currentText())
        except Exception as e:
            print("[audio pgm]", e)

    def _open_telao_all_monitors(self):
        """TELÃO em todos os monitores exceto o do moderador (principal + extras)."""
        screens = QGuiApplication.screens()
        if not screens:
            return
        primary = QGuiApplication.primaryScreen()
        targets = [i for i, sc in enumerate(screens) if sc is not primary]
        if not targets:
            targets = [0]
        self.output_window.move_to_screen(int(targets[0]), fullscreen=True)
        extras = getattr(self, "_telao_extras", None)
        if extras is None:
            extras = self._telao_extras = {}
        for idx in targets[1:]:
            pack = extras.get(idx)
            if pack is None:
                win = OutputWindow()
                deck = MPVDeck(win.surface, f"TELÃO {idx + 1}", muted=True,
                               no_audio=True, low_latency=True)
                extras[idx] = (win, deck)
                if getattr(self, "_comp_active", False) and self._comp_widget is not None:
                    gl = CompTextureWidget(self._comp_widget, "mix", win.aspect)
                    win.aspect._gl_child = gl
                    win.aspect.gl_mode = True
                    gl.show()
            else:
                win, deck = pack
            win.move_to_screen(int(idx), fullscreen=True)
        # fecha extras que não são mais alvo
        for idx in list(extras.keys()):
            if idx not in targets[1:]:
                win, deck = extras[idx]
                try:
                    if deck is not None:
                        deck.stop()
                except Exception as e:
                    print("[telao extra stop]", e)
                try:
                    win.hide()
                except Exception as e:
                    print("[telao extra hide]", e)
        try:
            self.output_state.setText("TELÃO: todos os monitores")
        except Exception:
            pass
        path = getattr(self, "pgm_path", None)
        if path:
            self._mirror_pgm_to_all_telao_extras(path)

    def _close_extra_telao_windows(self):
        for idx, pack in list((getattr(self, "_telao_extras", None) or {}).items()):
            try:
                win, deck = pack
            except Exception:
                continue
            try:
                if deck is not None:
                    deck.stop()
            except Exception as e:
                print("[telao extra stop]", e)
            try:
                if win.isFullScreen():
                    win.showNormal()
                win.hide()
            except Exception as e:
                print("[telao extra hide]", e)

    def _mirror_pgm_to_all_telao_extras(self, path=None):
        """Espelha o conteúdo do PGM nos telões extras (vídeo ou still)."""
        if self._comp_covers_pgm():
            return  # v3.0.0: extras desenham a textura composta
        extras = getattr(self, "_telao_extras", None) or {}
        if not extras:
            return
        path = path or getattr(self, "pgm_path", None)
        if not path:
            return
        kind = media_kind(path)
        for idx, pack in list(extras.items()):
            try:
                win, deck = pack
                if not win.isVisible():
                    continue
                if kind == "video":
                    win.aspect.show_video()
                    t = 0
                    try:
                        t = max(0, int(self.pgm.time() or 0))
                    except Exception:
                        t = 0
                    if deck is not None and deck.load(path, autoplay=False, start_ms=t):
                        try:
                            deck.set_rate(float(getattr(self, "current_rate", 1.0) or 1.0))
                        except Exception as e:
                            print("[telao extra rate]", e)
                        if self.pgm.is_playing():
                            deck.play()
                elif kind in ("image", "pdf", "slide"):
                    pix = self._still_pixmap_for(path)
                    if not pix.isNull():
                        if deck is not None:
                            deck.stop()
                        win.aspect.show_still(pix)
            except Exception as e:
                print(f"[telao extra {idx}]", e)

    def _ensure_telao_open_for_overlay(self):
        """Garante o TELÃO aberto p/ overlay de câmera. True se está visível."""
        try:
            if self.output_window.isVisible():
                self._telao_user_open = True
                return True
        except Exception as e:
            print("[telao overlay]", e)
        try:
            data = self.monitor_combo.currentData()
        except Exception:
            data = None
        try:
            if data == "todos":
                self._open_telao_all_monitors()
            else:
                idx = self._safe_telao_monitor_index(data)
                self.output_window.move_to_screen(int(idx), fullscreen=True)
            self._telao_user_open = True
            try:
                self.output_button.setObjectName("telaoBtnOn")
                self._fullscreen_btn_alive()
            except Exception as e:
                print("[telao overlay btn]", e)
            path = getattr(self, "pgm_path", None)
            if path:
                QTimer.singleShot(80, lambda p=path: self._push_pgm_to_telao_clean(p))
            return bool(self.output_window.isVisible())
        except Exception as e:
            print("[telao overlay open]", e)
            return False

    def _hide_cam_telao_overlay(self):
        ov = getattr(self, "telao_cam_overlay", None)
        if ov is not None:
            try:
                ov.hide()
            except Exception as e:
                print("[cam overlay hide]", e)

    def _restore_cam_overlay_on_telao(self):
        """Reabrindo o TELÃO: overlay de câmera volta se estava ligado."""
        if getattr(self, "_cam_to_telao", False) or getattr(self, "_cam2_to_telao", False):
            if getattr(self, "telao_cam_overlay", None) is None:
                self.telao_cam_overlay = CamTelaoOverlay(self)
            frame = getattr(self, "_cam_last_frame", None) or getattr(self, "_cam2_last_frame", None)
            if frame is not None:
                self.telao_cam_overlay.set_frame(frame)
            self.telao_cam_overlay.sync_to_telao()
            self.telao_cam_overlay.show()
            self.telao_cam_overlay.raise_()

    def _preferred_telao_monitor_index(self):
        """Monitor do TELÃO: combo (se válido) → nunca o do moderador se houver outro."""
        screens = []
        try:
            screens = list(QGuiApplication.screens() or [])
        except Exception:
            screens = []
        primary = None
        try:
            primary = QGuiApplication.primaryScreen()
        except Exception:
            primary = None
        studio_scr = None
        try:
            studio_scr = self.screen()
        except Exception:
            studio_scr = None

        def _is_moderator(i):
            try:
                s = screens[int(i)]
            except Exception:
                return True
            if primary is not None and s is primary:
                return True
            if studio_scr is not None and s is studio_scr:
                return True
            return False

        def _first_non_moderator():
            for i, s in enumerate(screens):
                if not _is_moderator(i):
                    return int(i)
            return 0

        # 1) escolha do combo, se não for o moderador
        try:
            data = self.monitor_combo.currentData()
            if data is not None and data != "todos":
                idx = int(data)
                if screens and 0 <= idx < len(screens):
                    if len(screens) <= 1 or not _is_moderator(idx):
                        return idx
                    # usuário marcou o moderador por engano → usa outro
                    return _first_non_moderator()
        except Exception:
            pass
        # 2) qualquer tela que não seja a do studio/primary
        try:
            if screens:
                return _first_non_moderator()
        except Exception:
            pass
        try:
            idx = getattr(self.output_window, "_screen_idx", None)
            if idx is not None and screens and 0 <= int(idx) < len(screens):
                if len(screens) <= 1 or not _is_moderator(idx):
                    return int(idx)
        except Exception:
            pass
        return 0

    def _safe_telao_monitor_index(self, idx=None):
        """Garante índice válido e, com 2+ monitores, evita cobrir o moderador."""
        try:
            screens = list(QGuiApplication.screens() or [])
        except Exception:
            screens = []
        if not screens:
            return 0
        try:
            if idx is None:
                idx = self._preferred_telao_monitor_index()
            idx = int(idx)
        except Exception:
            idx = 0
        idx = max(0, min(idx, len(screens) - 1))
        if len(screens) <= 1:
            return idx
        try:
            primary = QGuiApplication.primaryScreen()
            studio_scr = self.screen()
            s = screens[idx]
            if s is primary or s is studio_scr:
                for i, sc in enumerate(screens):
                    if sc is not primary and sc is not studio_scr:
                        return int(i)
        except Exception:
            pass
        return idx


    def _on_aspect_combo_changed(self):
        """Combo Fit/Stretch: só aspect em PGM + TELÃO (vídeo e still).

        Isolado do PgmTelaoMotor (sync play/seek). Não rebind forçado.
        """
        mode = "fit"
        try:
            mode = str(self.aspect_combo.currentData() or "fit").lower().strip()
        except Exception as e:
            log_rate_limited("StudioWindow._on_aspect_combo_changed", e)
        if mode not in ("fit", "stretch"):
            mode = "fit"

        # --- PGM (vídeo MPV + still imagem/PDF) — aspect only ---
        try:
            pg = self.pgm_aspect.geometry()
            pw, ph = max(2, int(pg.width())), max(2, int(pg.height()))
            self.pgm.set_aspect(mode, pw, ph)
        except Exception as e:
            print("[aspect combo:pgm video]", e)
        try:
            self.pgm_aspect.set_still_mode(mode)
            if getattr(self.pgm_aspect, "_mode", "") == "still":
                self.pgm_aspect._layout_child(defer_video=False)
        except Exception as e:
            print("[aspect combo:pgm still]", e)

        # --- TELÃO: aplicar SEMPRE no deck output (mesmo se flag falhar) ---
        # Grava _aspect_mode no output para sobreviver a load/rebind do mirror.
        try:
            mw = mh = 0
            try:
                g = self.output_window.geometry()
                mw, mh = int(g.width()), int(g.height())
            except Exception as e:
                log_rate_limited("StudioWindow._on_aspect_combo_changed", e)
            if mw < 64 or mh < 64:
                try:
                    screens = QGuiApplication.screens()
                    idx = int(getattr(self.output_window, "_screen_idx", 0) or 0)
                    if screens:
                        idx = max(0, min(idx, len(screens) - 1))
                        sg = screens[idx].geometry()
                        mw, mh = int(sg.width()), int(sg.height())
                except Exception:
                    mw, mh = 1920, 1080
            mw, mh = max(64, int(mw or 1920)), max(64, int(mh or 1080))
            # set_aspect no output mesmo com janela oculta — fica pronto p/ abrir
            self.output.set_aspect(mode, mw, mh)
            try:
                self.output_window.aspect.set_still_mode(mode)
                if getattr(self.output_window.aspect, "_mode", "") == "still":
                    self.output_window.aspect._layout_child(defer_video=False)
            except Exception as e:
                log_rate_limited("StudioWindow._on_aspect_combo_changed", e)
        except Exception as e:
            print("[aspect combo:output]", e)

        # layout completo do TELÃO se estiver aberto/visível
        try:
            self._apply_telao_format()
        except Exception as e:
            print("[aspect combo:telao]", e)

        # reforço PGM + TELÃO (MPV aplica property com atraso / pós-rebind)
        def _reinforce_both():
            try:
                pg = self.pgm_aspect.geometry()
                self.pgm.set_aspect(mode, max(2, int(pg.width())), max(2, int(pg.height())))
            except Exception as e:
                log_rate_limited("StudioWindow._on_aspect_combo_changed", e)
            try:
                if getattr(self.pgm_aspect, "_mode", "") == "still":
                    self.pgm_aspect.set_still_mode(mode)
                    self.pgm_aspect._layout_child(defer_video=False)
            except Exception as e:
                log_rate_limited("StudioWindow._on_aspect_combo_changed", e)
            try:
                g = self.output_window.geometry()
                ow, oh = max(64, int(g.width())), max(64, int(g.height()))
                self.output.set_aspect(mode, ow, oh)
            except Exception:
                try:
                    self.output.set_aspect(mode, 1920, 1080)
                except Exception as e:
                    log_rate_limited("StudioWindow._on_aspect_combo_changed", e)
            try:
                if self._telao_is_open() or self.output_window.isVisible():
                    self._apply_telao_format()
            except Exception as e:
                log_rate_limited("StudioWindow._on_aspect_combo_changed", e)
        try:
            QTimer.singleShot(50, _reinforce_both)
            QTimer.singleShot(180, _reinforce_both)
            QTimer.singleShot(400, _reinforce_both)
        except Exception as e:
            log_rate_limited("StudioWindow._on_aspect_combo_changed", e)

    def _apply_telao_format(self):
        """ISOLADO — apenas Fit / Stretch no TELÃO (vídeo + imagem).

        Não altera toggle_output nem PgmTelaoMotor (sync).
        """
        try:
            open_flag = bool(getattr(self, "_telao_user_open", False))
            visible = bool(self.output_window.isVisible())
            if not open_flag and not visible:
                # ainda assim grava o modo no deck para o próximo open/load
                try:
                    mode0 = str(self.aspect_combo.currentData() or "fit").lower().strip()
                    if mode0 not in ("fit", "stretch"):
                        mode0 = "fit"
                    self.output.set_aspect(mode0, 1920, 1080)
                except Exception as e:
                    log_rate_limited("StudioWindow._apply_telao_format", e)
                return
        except Exception:
            return

        mode = "fit"
        try:
            mode = str(self.aspect_combo.currentData() or "fit").lower().strip()
        except Exception as e:
            log_rate_limited("StudioWindow._apply_telao_format", e)
        if mode not in ("fit", "stretch"):
            mode = "fit"

        # tamanho real da janela do TELÃO (mais confiável que só o QScreen)
        mw = mh = 0
        try:
            g = self.output_window.geometry()
            mw, mh = int(g.width()), int(g.height())
        except Exception as e:
            log_rate_limited("StudioWindow._apply_telao_format", e)
        if mw < 64 or mh < 64:
            try:
                idx = int(getattr(self.output_window, "_screen_idx", 0) or 0)
                screens = QGuiApplication.screens()
                if screens:
                    idx = max(0, min(idx, len(screens) - 1))
                    sg = screens[idx].geometry()
                    mw, mh = int(sg.width()), int(sg.height())
            except Exception:
                mw, mh = 1920, 1080
        mw, mh = max(64, mw), max(64, mh)

        # superfície 100% da janela
        try:
            box = self.output_window.aspect
            box._frame = (0, 0, mw, mh)
            box._still_mode = "stretch" if mode == "stretch" else "fit"
            box._layout_child(defer_video=False)
        except Exception as e:
            print("[telao format layout]", e)

        # vídeo (MPV do TELÃO)
        try:
            self.output.set_aspect(mode, mw, mh)
        except Exception as e:
            print("[telao format video]", e)

        # imagem/PDF ainda no ar
        try:
            self.output_window.aspect.set_still_mode(mode)
        except Exception as e:
            log_rate_limited("StudioWindow._apply_telao_format", e)

        # reforço curto (MPV aplica property com delay) — só aspect, sem push/sync
        def _reinforce():
            try:
                if not self._telao_is_open():
                    return
                self.output.set_aspect(mode, mw, mh)
                try:
                    self.output_window.aspect.set_still_mode(mode)
                    self.output_window.aspect._layout_child(defer_video=False)
                except Exception as e:
                    log_rate_limited("StudioWindow._apply_telao_format", e)
            except Exception as e:
                log_rate_limited("StudioWindow._apply_telao_format", e)
        try:
            QTimer.singleShot(50, _reinforce)
            QTimer.singleShot(180, _reinforce)
        except Exception as e:
            log_rate_limited("StudioWindow._apply_telao_format", e)


    def apply_telao_aspect(self, force_bind=False):
        """Fit/Stretch no PGM/PVW; TELÃO via _apply_telao_format (isolado do sync)."""
        try:
            force_bind = bool(force_bind) if not isinstance(force_bind, int) else False
        except Exception:
            force_bind = False
        try:
            StudioAspectMotor.apply_all_studio(self, force_bind=force_bind)
        except Exception as e:
            print("[apply_telao_aspect]", e)
        try:
            if self._telao_is_open():
                self._apply_telao_format()
        except Exception as e:
            log_rate_limited("StudioWindow.apply_telao_aspect", e)
        try:
            if getattr(self, "_telao_gl", None) is not None:
                fmt = str(self.aspect_combo.currentData() or "fit")
                self._telao_gl.stretch = (fmt == "stretch")
                self._telao_gl.update()
        except Exception:
            pass
        try:
            return str(self.aspect_combo.currentData() or "fit")
        except Exception:
            return "fit"


    def get_media_info(self, path, want_thumb=True):
        """Duração + miniatura leve. Nunca bloqueia a UI com sleep/play de vídeo.
        Miniaturas de vídeo são geradas de forma adiada (fila) para não travar
        ao importar várias mídias de uma vez.
        """
        if path in self.thumbnail_cache:
            return self.thumbnail_cache[path]
        kind = media_kind(path)
        duration_ms = 0
        thumb_path = None
        base, page = split_media_ref(path)
        if kind == "image":
            try:
                pix = QPixmap(base)
                if not pix.isNull():
                    fd, tmp = tempfile.mkstemp(suffix=".png")
                    os.close(fd)
                    pix.scaled(160, 90, Qt.KeepAspectRatio, Qt.FastTransformation).save(tmp, "PNG")
                    thumb_path = tmp
            except Exception:
                pass
            self.thumbnail_cache[path] = (0, thumb_path)
            self._thumb_cache_trim()
            return 0, thumb_path
        if kind in ("pdf", "slide"):
            try:
                pix = render_pdf_page(base, page or 0, max_w=160)
                if not pix.isNull():
                    fd, tmp = tempfile.mkstemp(suffix=".png")
                    os.close(fd)
                    pix.save(tmp, "PNG")
                    thumb_path = tmp
            except Exception:
                pass
            self.thumbnail_cache[path] = (0, thumb_path)
            self._thumb_cache_trim()
            return 0, thumb_path
        # Vídeo: NUNCA faz parse síncrono aqui (trava a UI em lote).
        # Duração + miniatura vão para a fila auxiliar.
        cached = self.thumbnail_cache.get(path)
        if cached and isinstance(cached, tuple):
            duration_ms = int(cached[0] or 0)
            thumb_path = cached[1] if len(cached) > 1 else None
            # já tem duração + miniatura → não reprocessa
            if duration_ms > 0 and thumb_path and os.path.isfile(str(thumb_path)):
                return duration_ms, thumb_path
        else:
            duration_ms = 0
            thumb_path = None
            self.thumbnail_cache[path] = (0, None)
            self._thumb_cache_trim()
        # enfileira para obter duração e/ou primeiro frame
        self._enqueue_video_thumb(path)
        return duration_ms, thumb_path

    def _thumb_cache_trim(self, max_entries=400):
        """Evita crescimento ilimitado do cache de miniaturas."""
        try:
            if len(self.thumbnail_cache) <= max_entries:
                return
            # remove entradas mais antigas (ordem de inserção em dict moderno)
            excess = len(self.thumbnail_cache) - max_entries
            keys = list(self.thumbnail_cache.keys())[:excess]
            for k in keys:
                self.thumbnail_cache.pop(k, None)
        except Exception:
            pass

    def _ensure_thumb_worker(self):
        """Cria (uma vez) e inicia o ThumbWorker das miniaturas."""
        worker = getattr(self, "_thumb_worker", None)
        if worker is None:
            worker = ThumbWorker(busy_check=self._vlc_decks_busy, parent=self)
            worker.done.connect(self._on_thumb_done)
            self._thumb_worker = worker
            worker.start()
        return worker

    def _cancel_pending_thumbs(self):
        """Troca de projeto: descarta miniaturas pendentes e resultados
        atrasados (geração antiga é ignorada em _on_thumb_done)."""
        worker = getattr(self, "_thumb_worker", None)
        if worker is not None:
            try:
                worker.cancel_pending()
            except Exception as e:
                print("[thumb cancel]", e)
        self._thumb_queued = set()
        self._still_thumb_queued = set()

    def _enqueue_video_thumb(self, path):
        """Enfileira duração+miniatura do vídeo no ThumbWorker."""
        if not hasattr(self, "_thumb_queued"):
            self._thumb_queued = set()
        if path in self._thumb_queued:
            return
        # limita a fila para não acumular centenas de jobs
        if len(self._thumb_queued) >= 80:
            return
        self._thumb_queued.add(path)
        self._ensure_thumb_worker().enqueue({"type": "video", "path": path})

    def _vlc_decks_busy(self):
        """True quando o motor de apresentação está em operação crítica.
        Miniaturas auxiliares esperam para não competir com libvlc dos decks.
        """
        if getattr(self, "_vlc_op_busy", False):
            return True
        if getattr(self, "transition_running", False) or getattr(self, "ftb_running", False):
            return True
        if getattr(self, "ppt_fade_running", False):
            return True
        if getattr(self, "_loading_pvw", False):
            return True
        if getattr(self, "_window_moving", False):
            return True
        return False

    def _vlc_begin_op(self):
        """Marca operação no motor VLC dos decks (TAKE/CUT/load)."""
        self._vlc_op_busy = True

    def _vlc_end_op(self, delay_ms=120):
        """Libera flag após a operação assentar no player."""
        def _clear():
            self._vlc_op_busy = False
        QTimer.singleShot(max(0, int(delay_ms)), _clear)

    def _apply_thumb_to_playlist_item(self, path, duration_ms, thumb_path):
        try:
            for i in range(self.playlist.count()):
                it = self.playlist.item(i)
                if not it or it.data(Qt.UserRole) != path:
                    continue
                kind = it.data(Qt.UserRole + 1) or media_kind(path)
                if kind == "video" and duration_ms:
                    name = Path(split_media_ref(path)[0]).name
                    it.setText(name + "\n" + self.format_duration(duration_ms))
                if thumb_path and os.path.exists(thumb_path):
                    pix = QPixmap(thumb_path)
                    if not pix.isNull():
                        it.setIcon(QIcon(normalize_playlist_thumb(pix)))
                    try:
                        os.remove(thumb_path)
                    except Exception:
                        pass
                break
        except Exception as e:
            print(f"[thumb apply] {e}")

    def format_duration(self, ms):
        if ms <= 0:
            return "--:--"
        s = int(ms / 1000)
        m, s = divmod(s, 60)
        if m >= 60:
            h, m = divmod(m, 60)
            return f"{h:02d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"

    def add_videos(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Adicionar mídias", "",
            "Mídias suportadas (*.mp4 *.mkv *.avi *.mov *.webm *.jpg *.jpeg *.png *.bmp "
            "*.webp *.gif *.pdf *.ppt *.pptx *.odp);;"
            "Vídeos (*.mp4 *.mkv *.mov *.avi);;"
            "Imagens (*.jpg *.jpeg *.png *.bmp *.webp);;"
            "PDF (*.pdf);;"
            "Slides (*.ppt *.pptx *.odp);;"
            "Todos (*.*)"
        )
        if not files:
            return
        self._import_files_safe(files)

    def _import_files_safe(self, files):
        """Importa em lote SEM bloquear a UI.
        Processa poucos arquivos por tick via QTimer; thumbs/duração em fila.
        """
        if not files:
            return
        files = [f for f in files if f]
        if not files:
            return
        # se já há import em andamento, acumula na fila
        if getattr(self, "_import_busy", False):
            q = getattr(self, "_import_pending", [])
            q.extend(files)
            self._import_pending = q
            self.trans_state.setText(f"Na fila… +{len(files)}")
            return
        try:
            self._emergency_save(reason="pre-import")
        except Exception as e:
            print("[StudioWindow._import_files_safe]", e)
        self._import_busy = True
        self._import_list = list(files)
        self._import_total = len(files)
        self._import_done = 0
        self._import_errors = 0
        self.trans_state.setText(f"Importando 0/{self._import_total}…")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        QTimer.singleShot(10, self._import_tick)

    def _import_tick(self):
        """Processa 1–2 arquivos por ciclo e devolve o controle ao event loop."""
        try:
            batch = getattr(self, "_import_list", None) or []
            if not batch:
                # puxa pendências enfileiradas durante o lote
                pending = getattr(self, "_import_pending", None) or []
                if pending:
                    self._import_pending = []
                    self._import_list = list(pending)
                    self._import_total = len(pending)
                    self._import_done = 0
                    batch = self._import_list
                else:
                    self._import_finish()
                    return
            # 1 arquivo por tick (slides/PDF podem expandir em muitas páginas)
            path = batch.pop(0)
            self._import_list = batch
            try:
                self._import_media_path(path, bulk=True)
            except Exception as e:
                self._import_errors = int(getattr(self, "_import_errors", 0)) + 1
                print(f"[import] {path}: {e}")
            self._import_done = int(getattr(self, "_import_done", 0)) + 1
            done = self._import_done
            total = max(1, int(getattr(self, "_import_total", 1)))
            self.trans_state.setText(f"Importando {done}/{total}…")
            # autosave periódico
            if done % 10 == 0:
                try:
                    self._emergency_save(reason="import-batch")
                except Exception as e:
                    print("[StudioWindow._import_tick]", e)
            QApplication.processEvents()
            # intervalo: mais folga se VLC/decks ocupados
            delay = 35 if self._vlc_decks_busy() else 5
            QTimer.singleShot(delay, self._import_tick)
        except Exception as e:
            print(f"[import_tick] {e}")
            self._import_finish()

    def _import_finish(self):
        self._import_busy = False
        self._import_list = []
        try:
            QApplication.restoreOverrideCursor()
        except Exception as e:
            print("[StudioWindow._import_finish]", e)
        try:
            self.mark_dirty()
            self._emergency_save(reason="post-import")
        except Exception as e:
            print("[StudioWindow._import_finish]", e)
        err = int(getattr(self, "_import_errors", 0) or 0)
        msg = f"Playlist · {self.playlist.count()} itens"
        if err:
            msg += f" · {err} falha(s)"
        self.trans_state.setText(msg)
        QTimer.singleShot(2500, lambda: self.trans_state.setText(
            "MODO PPT" if getattr(self, "modo_ppt", False) else ""
        ))
        if self.playlist.count() > 0 and self.playlist.currentRow() < 0:
            self.playlist.setCurrentRow(0)


    def _import_media_path(self, path, bulk=False):
        kind = media_kind(path)
        if kind == "unknown":
            return
        if kind == "pdf":
            self._import_pdf(path, bulk=bulk)
            return
        if kind == "slide":
            self._import_slides(path, bulk=bulk)
            return
        self._add_playlist_item(path, kind=kind, heavy=not bulk)

    
    def _enqueue_page_items(self, path, n_pages, kind="pdf", bulk=True, label=None):
        """Enfileira páginas PDF/slide para add em fatias (fluidez)."""
        if not hasattr(self, "_page_item_queue"):
            self._page_item_queue = []
            self._page_item_busy = False
        label = label or Path(split_media_ref(path)[0]).name
        for i in range(int(n_pages)):
            if kind == "slide":
                disp = f"📑 {label}  ·  {i+1}/{n_pages}"
            else:
                disp = f"{label}  ·  p.{i+1}/{n_pages}"
            page_path = f"{path}#{i}"
            # herda formato já definido para este PDF/PPT (todas as páginas)
            try:
                if getattr(self, "_media_formats", None) is not None:
                    base_fmt = self._media_formats.get(path) or self._media_formats.get(str(Path(path).resolve()) if False else path)
                    if base_fmt:
                        self._media_formats[page_path] = base_fmt
            except Exception:
                pass
            self._page_item_queue.append({
                "path": page_path,
                "kind": kind,
                "page": i,
                "display_name": disp,
                "heavy": not bulk,
            })
        if not self._page_item_busy:
            QTimer.singleShot(5, self._process_page_item_queue)

    def _process_page_item_queue(self):
        q = getattr(self, "_page_item_queue", None)
        if not q:
            self._page_item_busy = False
            return
        self._page_item_busy = True
        # processa até 4 páginas por tick
        batch = min(4, len(q))
        for _ in range(batch):
            if not q:
                break
            job = q.pop(0)
            try:
                self._add_playlist_item(
                    job["path"],
                    kind=job["kind"],
                    page=job.get("page"),
                    display_name=job.get("display_name"),
                    heavy=job.get("heavy", False),
                )
            except Exception as e:
                print(f"[page item] {e}")
        if q:
            delay = 25 if not self._vlc_decks_busy() else 60
            QTimer.singleShot(delay, self._process_page_item_queue)
        else:
            self._page_item_busy = False
            self.mark_dirty()

    def _import_pdf(self, path, bulk=False):
        if not PYMUPDF_OK:
            if not bulk:
                QMessageBox.warning(
                    self, "PDF",
                    "Para ler PDF, instale:\n\npip install pymupdf"
                )
            return
        try:
            doc = fitz.open(path)
            n = int(doc.page_count or 0)
            doc.close()
        except Exception as e:
            if not bulk:
                QMessageBox.critical(self, "PDF", str(e))
            else:
                print(f"[PDF] {e}")
            return
        max_pages = 200
        if n > max_pages:
            print(f"[PDF] {Path(path).name}: {n} páginas — importando as primeiras {max_pages}")
            n = max_pages
        # adiciona páginas em fatias (não trava UI)
        self._enqueue_page_items(path, n, kind="pdf", bulk=bulk, label=Path(path).name)

    def _import_slides(self, path, bulk=False):
        """Converte PPT em background (worker) e depois adiciona páginas."""
        if not PYMUPDF_OK:
            if not bulk:
                QMessageBox.warning(
                    self, "PowerPoint / Slides",
                    "Para slides, instale:\n\n    pip install pymupdf\n\n"
                    "E LibreOffice ou PowerPoint no PC."
                )
            return
        nome = Path(path).name
        self.trans_state.setText(f"Convertendo {nome}…")
        # evita vários converts simultâneos
        if getattr(self, "_slide_worker", None) is not None and self._slide_worker.isRunning():
            q = getattr(self, "_slide_convert_queue", [])
            q.append((path, bulk))
            self._slide_convert_queue = q
            self.trans_state.setText(f"Slides na fila… ({len(q)})")
            return
        self._slide_worker = SlideConvertWorker(path, self)
        self._slide_worker.finished_ok.connect(
            lambda orig, pdf, b=bulk: self._on_slide_converted(orig, pdf, b)
        )
        self._slide_worker.failed.connect(
            lambda orig, msg, b=bulk: self._on_slide_convert_failed(orig, msg, b)
        )
        self._slide_worker.start()

    def _on_slide_converted(self, orig_path, pdf, bulk=False):
        nome = Path(orig_path).name
        try:
            doc = fitz.open(pdf)
            n = doc.page_count
            doc.close()
        except Exception as e:
            if not bulk:
                QMessageBox.critical(self, "Slides", str(e))
            self._slide_worker_next()
            return
        max_pages = 200
        n = min(n, max_pages)
        self.trans_state.setText(f"Importando {n} slides…")
        self._enqueue_page_items(pdf, n, kind="slide", bulk=bulk, label=nome)
        if not bulk:
            QTimer.singleShot(800, lambda: self.trans_state.setText(
                f"PPT pronto · {n} slides" if not getattr(self, "modo_ppt", False)
                else "MODO PPT"
            ))
            QTimer.singleShot(2800, lambda: self.trans_state.setText(
                "MODO PPT" if getattr(self, "modo_ppt", False) else ""
            ))
        self.mark_dirty()
        self._slide_worker_next()

    def _on_slide_convert_failed(self, orig_path, msg, bulk=False):
        print(f"[SLIDE] {orig_path}: {msg}")
        if not bulk:
            QMessageBox.warning(self, "Conversão falhou", f"{Path(orig_path).name}\n{msg}")
        self._slide_worker_next()

    def _slide_worker_next(self):
        q = getattr(self, "_slide_convert_queue", None) or []
        self._slide_worker = None
        if not q:
            return
        path, bulk = q.pop(0)
        self._slide_convert_queue = q
        self._import_slides(path, bulk=bulk)



    def _insert_playlist_path(self, path, row=-1):
        """Insere 1x o path na playlist na linha escolhida (drag Inputs → playlist)."""
        path = str(path or "")
        if not path or not os.path.isfile(path):
            return
        if media_kind(path) == "unknown":
            return
        # evita reentrada / spam
        now = time.time()
        key = os.path.normcase(os.path.abspath(path))
        last = getattr(self, "_last_insert_drop", None)
        if last and last[0] == key and (now - last[1]) < 0.35:
            return
        self._last_insert_drop = (key, now)
        before = self.playlist.count()
        try:
            self._add_playlist_item(path, heavy=False)
        except Exception as e:
            print("[insert playlist]", e)
            return
        if self.playlist.count() <= before:
            return
        try:
            row = int(row) if row is not None else -1
        except Exception:
            row = -1
        if row < 0:
            return
        try:
            last_i = self.playlist.count() - 1
            it = self.playlist.takeItem(last_i)
            row = max(0, min(int(row), self.playlist.count()))
            self.playlist.insertItem(row, it)
            self.playlist.setCurrentRow(row)
        except Exception as e:
            print("[insert row]", e)

    def _add_playlist_item(self, path, kind=None, page=None, display_name=None, heavy=True):
        """Adiciona item na playlist com formato SRC/WS/4:3 por item/página."""
        kind = kind or media_kind(path)
        if kind == "unknown":
            return
        duration_ms = 0
        if heavy and kind == "video":
            try:
                duration_ms, _ = self.get_media_info(path, want_thumb=True)
            except Exception as e:
                print(f"[playlist item info] {e}")
                duration_ms = 0
        elif kind == "video":
            try:
                self._enqueue_video_thumb(path)
            except Exception:
                pass
        if display_name:
            label = display_name
        elif kind == "image":
            label = "🖼  %s\nFoto" % Path(split_media_ref(path)[0]).name
        elif kind == "pdf":
            base_name = Path(split_media_ref(path)[0]).name
            label = "📄  %s" % base_name
            if page is not None:
                label = "📄  %s  ·  p.%s" % (base_name, int(page) + 1)
        elif kind == "slide":
            base_name = Path(split_media_ref(path)[0]).name
            label = "📑  %s" % base_name
            if page is not None:
                label = "📑  %s  ·  %s" % (base_name, int(page) + 1)
        else:
            name = Path(split_media_ref(path)[0]).name
            if duration_ms and kind == "video":
                sec = max(0, int(duration_ms // 1000))
                label = "%s\n%02d:%02d" % (name, sec // 60, sec % 60)
            else:
                label = name
        aspect = "source"
        try:
            aspect = self._media_format_of(path)
        except Exception:
            aspect = "source"
        item = QListWidgetItem()
        item.setData(Qt.UserRole, path)
        item.setData(Qt.UserRole + 1, kind)
        item.setData(Qt.UserRole + 4, aspect)
        if page is not None:
            item.setData(Qt.UserRole + 2, page)
        item.setToolTip("%s  ·  %s  ·  fmt=%s" % (str(kind).upper(), path, aspect))
        try:
            item.setSizeHint(QSize(200, 56))
        except Exception:
            pass
        self.playlist.addItem(item)
        try:
            tile = PlaylistTileWidget(self, path, kind, label, aspect=aspect)
            self.playlist.setItemWidget(item, tile)
            if heavy and kind == "image":
                try:
                    pix = QPixmap(split_media_ref(path)[0])
                    if not pix.isNull():
                        tile.set_thumb(normalize_playlist_thumb(pix, 64, 36))
                except Exception:
                    pass
            elif heavy and kind in ("pdf", "slide"):
                try:
                    base, pg = split_media_ref(path)
                    pg = page if page is not None else (pg or 0)
                    if PYMUPDF_OK:
                        pix = render_pdf_page(base, int(pg or 0), max_w=160)
                        if pix is not None and not pix.isNull():
                            tile.set_thumb(normalize_playlist_thumb(pix, 64, 36))
                except Exception as e:
                    print("[playlist pdf thumb]", e)
            elif kind in ("image", "pdf", "slide"):
                try:
                    self._enqueue_still_thumb(path, kind)
                except Exception:
                    pass
        except Exception as e:
            print("[playlist tile]", e)
            try:
                item.setText(label)
            except Exception:
                pass
        self.mark_dirty()


    def _on_thumb_done(self, result):
        """Aplica na GUI o resultado do ThumbWorker (sinal, thread da GUI)."""
        try:
            worker = getattr(self, "_thumb_worker", None)
            if worker is not None and result.get("gen") != worker.generation:
                # resultado de antes da troca de projeto: descarta
                tmp = result.get("thumb_path")
                if tmp:
                    try:
                        os.remove(tmp)
                    except Exception:
                        pass
                return
            rtype = result.get("type")
            if rtype == "video":
                self._on_video_thumb_done(result)
            elif rtype == "still":
                self._on_still_thumb_done(result)
            elif rtype == "input":
                self._on_input_thumb_done(result)
        except Exception as e:
            print("[thumb done]", e)

    def _on_video_thumb_done(self, result):
        path = result.get("path")
        duration_ms = int(result.get("duration_ms") or 0)
        thumb_path = result.get("thumb_path")
        final = bool(result.get("final"))
        prev = self.thumbnail_cache.get(path)
        old_thumb = prev[1] if isinstance(prev, tuple) and len(prev) > 1 else None
        final_thumb = thumb_path or old_thumb
        final_duration = duration_ms or (prev[0] if isinstance(prev, tuple) else 0)
        if final_duration or final_thumb:
            self.thumbnail_cache[path] = (final_duration, final_thumb)
            self._thumb_cache_trim()
            self._apply_thumb_to_playlist_item(path, final_duration, final_thumb)
        if not final:
            return
        self._thumb_queued.discard(path)
        # duração ok mas snapshot falhou: tenta mais uma vez, como antes
        if duration_ms > 0 and not thumb_path and not result.get("error"):
            if path not in getattr(self, "_thumb_retry_set", set()):
                if not hasattr(self, "_thumb_retry_set"):
                    self._thumb_retry_set = set()
                self._thumb_retry_set.add(path)
                QTimer.singleShot(800, lambda p=path: self._enqueue_video_thumb(p))

    def _on_still_thumb_done(self, result):
        path = result.get("path")
        self._still_thumb_queued.discard(path)
        img = result.get("image")
        if img is None or img.isNull():
            return
        icon = QIcon(normalize_playlist_thumb(QPixmap.fromImage(img)))
        for i in range(self.playlist.count()):
            it = self.playlist.item(i)
            if it and it.data(Qt.UserRole) == path:
                it.setIcon(icon)
                break

    def _on_input_thumb_done(self, result):
        item = result.get("item")
        tile = result.get("tile")
        num = result.get("num")
        kind = result.get("kind")
        img = result.get("image")
        if img is None or img.isNull() or item is None:
            return
        pix = QPixmap.fromImage(img)
        raw = pix.scaled(128, 72, Qt.KeepAspectRatioByExpanding,
                         Qt.SmoothTransformation)
        if raw.width() > 128 or raw.height() > 72:
            x = max(0, (raw.width() - 128) // 2)
            y = max(0, (raw.height() - 72) // 2)
            raw = raw.copy(x, y, 128, 72)
        try:
            item.setData(Qt.UserRole + 2, raw)
        except Exception:
            pass
        w = tile
        if w is None:
            try:
                w = self.inputs_list.itemWidget(item)
            except Exception:
                w = None
        if w is not None and hasattr(w, "set_thumb"):
            try:
                item.setIcon(QIcon())
                item.setText("")
            except Exception:
                pass
            w.set_thumb(raw)
        else:
            try:
                composed = self._inputs_compose_tile_pixmap(
                    raw, num, has_audio=(kind == "video"))
                item.setIcon(QIcon(composed))
            except Exception as e:
                print("[inputs thumb compose]", e)

    def _enqueue_still_thumb(self, path, kind=None):
        """Enfileira miniatura de imagem/PDF/slide no ThumbWorker."""
        if not hasattr(self, "_still_thumb_queued"):
            self._still_thumb_queued = set()
        if path in self._still_thumb_queued:
            return
        self._still_thumb_queued.add(path)
        self._ensure_thumb_worker().enqueue({"type": "still", "path": path})

    def remove_selected(self):
        row = self.playlist.currentRow()
        if row >= 0:
            self.playlist.takeItem(row)
            self.mark_dirty()


    def clear_pvw(self):
        """Limpa somente o PVW (não apaga playlist)."""
        try:
            self.pvw.stop()
        except Exception as e:
            print("[StudioWindow.clear_pvw]", e)
        self.pvw_path = None
        self.pvw_kind = None
        try:
            self.pvw_aspect.force_blank()
        except Exception as e:
            print("[StudioWindow.clear_pvw]", e)
        try:
            self.pvw_file.setText("Nenhum vídeo")
            self.pvw_state.setText("PVW: vazio")
        except Exception as e:
            print("[StudioWindow.clear_pvw]", e)
        try:
            # still preto
            from PySide6.QtGui import QPixmap, QColor
            pix = QPixmap(16, 9)
            pix.fill(QColor(0, 0, 0))
            self.pvw_aspect.show_still(pix)
        except Exception as e:
            print("[StudioWindow.clear_pvw]", e)
        self.update_deck_borders()

    def clear_pgm(self):
        """Limpa somente o PGM (não apaga playlist)."""
        try:
            self.pgm.stop()
        except Exception as e:
            print("[StudioWindow.clear_pgm]", e)
        try:
            self.output.stop()
        except Exception as e:
            print("[cut stop decks]", e)
        self.pgm_path = None
        self.pgm_kind = None
        try:
            self.pgm_aspect.force_blank()
        except Exception as e:
            print("[StudioWindow.clear_pgm]", e)
        try:
            self.pgm_file.setText("Nada no programa")
            self.pgm_state.setText("PGM: vazio")
            self.set_live_status("OFFLINE")
        except Exception as e:
            print("[StudioWindow.clear_pgm]", e)
        try:
            from PySide6.QtGui import QPixmap, QColor
            pix = QPixmap(16, 9)
            pix.fill(QColor(0, 0, 0))
            self.pgm_aspect.show_still(pix)
        except Exception as e:
            print("[StudioWindow.clear_pgm]", e)
        self.update_deck_borders()

    def clear_playlist(self):
        if self.playlist.count() > 0:
            r = QMessageBox.question(
                self, "Limpar playlist",
                "Tem certeza que deseja limpar toda a playlist?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if r != QMessageBox.Yes:
                return False
        # filas de importação antigas não podem despejar itens depois do limpar
        self._import_gen = getattr(self, "_import_gen", 0) + 1
        for attr in ("_page_item_queue", "_import_list", "_import_pending"):
            try:
                q = getattr(self, attr, None)
                if isinstance(q, list):
                    q.clear()
            except Exception as e:
                print("[clear import queue]", e)
        self.stop_all()
        self.playlist.clear()
        self.thumbnail_cache.clear()
        self.media_marks.clear()
        self._cancel_pending_thumbs()
        self.pvw_path = None
        self.pgm_path = None
        self.pvw_file.setText("Nenhum vídeo")
        self.pgm_file.setText("Nada no programa")
        if self.in_label is not None:
            self.in_label.setText("IN: --:--")
        if self.out_label is not None:
            self.out_label.setText("OUT: --:--")
        self.set_live_status("OFFLINE")
        self.update_deck_borders()
        self.mark_dirty()
        return True

    def _projects_dir(self):
        d = Path.home() / "Documents" / "A_Media_Presenter" / "Projetos"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def mark_dirty(self):
        """Marca projeto para auto-salvar."""
        self._dirty = True

    @staticmethod
    def _write_json_atomic(path, data):
        """Escreve via .tmp + os.replace: crash no meio não corrompe o arquivo."""
        tmp = str(path) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, str(path))

    def _autosave_silencioso(self):
        """Salva em segundo plano a cada ~4s se houver mudanças (inclusive vazio)."""
        if not self._dirty:
            return
        if getattr(self, "transition_running", False):
            return  # serializar+gravar JSON não cai no meio do fade
        try:
            path = self._autosave_path or str(self._projects_dir() / "autosave_a_media_presenter.json")
            self._autosave_path = path
            data = self._serializar_projeto()
            data["autosave"] = True
            self._write_json_atomic(path, data)
            self._dirty = False
        except Exception as e:
            print(f"[autosave] {e}")

    def _emergency_save(self, reason="manual"):
        """Salva de emergência (pré-import, crash, fechamento).
        Grava em autosave + EMERGENCY_autosave.json para recuperação.
        """
        try:
            data = self._serializar_projeto()
            data["autosave"] = True
            data["emergency"] = True
            data["emergency_reason"] = str(reason)
            import time as _time
            data["emergency_ts"] = _time.time()
            # caminho principal de autosave
            path = self._autosave_path or str(self._projects_dir() / "autosave_a_media_presenter.json")
            self._autosave_path = path
            self._write_json_atomic(path, data)
            # cópia de emergência dedicada
            try:
                self._write_json_atomic(emergency_project_path(), data)
            except Exception as e:
                print("[emergency copy]", e)
            self._dirty = False
            return True
        except Exception as e:
            print(f"[emergency_save:{reason}] {e}")
            return False

    def _recents_file(self):
        return self._projects_dir() / "recentes.json"

    def _load_recents(self):
        try:
            p = self._recents_file()
            if p.exists():
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return [x for x in data.get("recentes", []) if os.path.isfile(x)]
        except Exception:
            pass
        return []

    def _save_recents(self, path):
        recents = self._load_recents()
        path = str(path)
        if path in recents:
            recents.remove(path)
        recents.insert(0, path)
        recents = recents[:12]
        try:
            with open(self._recents_file(), "w", encoding="utf-8") as f:
                json.dump({"recentes": recents}, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def _serializar_projeto(self):
        data = {
            "version": 2,
            "app": "A Media Presenter",
            "modulo": 1,
            "items": [],
            "pvw_path": self.pvw_path,
            "pgm_path": self.pgm_path,
            "auto_next": self.auto_next,
            "loop_current": self.loop_current,
            "rate": self.current_rate,
            "aspect": self.aspect_combo.currentData() if hasattr(self, "aspect_combo") else "stretch",
        }
        for i in range(self.playlist.count()):
            p = self.playlist.item(i).data(Qt.UserRole)
            marks = self.media_marks.get(p, {"in": None, "out": None})
            data["items"].append({
                "path": p,
                "in": marks.get("in"),
                "out": marks.get("out"),
            })
        return data

    def _abrir_projeto_arquivo(self, path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Não foi possível abrir:\n{e}")
            return False
        if not isinstance(data, dict):
            QMessageBox.critical(self, "Erro", "Arquivo de projeto inválido (formato inesperado).")
            return False
        self._cancel_pending_thumbs()
        if not self.clear_playlist():
            return False  # operador disse "Não": não mistura os dois projetos
        for entry in data.get("items", []) or []:
            if not isinstance(entry, dict):
                continue
            p = entry.get("path")
            if not p:
                continue
            # "arquivo.pdf#3" e refs crono:// / cam:// não são arquivos comuns
            if os.path.isfile(split_media_ref(p)[0]) or media_kind(p) in ("crono", "crono_pip", "camera"):
                self.media_marks[p] = {"in": entry.get("in"), "out": entry.get("out")}
                self._add_playlist_item(p)
            else:
                print("[abrir projeto] item ignorado (não encontrado):", p)
        # Restaura opções
        self.auto_next = bool(data.get("auto_next", True))
        self.auto_next_cb.setChecked(self.auto_next)
        self.loop_current = bool(data.get("loop_current", False))
        self.loop_cb.setChecked(self.loop_current)
        try:
            rate = float(data.get("rate", 1.0))
            self.current_rate = rate
            if self.rate_combo is not None:
                txt = f"{rate}x" if rate != 1.0 else "1.0x"
                idx = self.rate_combo.findText(txt)
                if idx >= 0:
                    self.rate_combo.setCurrentIndex(idx)
        except Exception:
            pass
        aspect = data.get("aspect", "stretch")
        for i in range(self.aspect_combo.count()):
            if self.aspect_combo.itemData(i) == aspect:
                self.aspect_combo.setCurrentIndex(i)
                break
        # Carrega PVW/PGM se existirem
        pvw = data.get("pvw_path")
        if pvw and (os.path.isfile(split_media_ref(pvw)[0]) or media_kind(pvw) in ("crono", "crono_pip", "camera")):
            self.load_pvw(pvw)
        pgm = data.get("pgm_path")
        if pgm and (os.path.isfile(split_media_ref(pgm)[0]) or media_kind(pgm) in ("crono", "crono_pip", "camera")):
            self._fader_cancel_if_active()
            self._do_cut(pgm)
            self.pause_pgm()
        if self.playlist.count() > 0 and self.playlist.currentRow() < 0:
            self.playlist.setCurrentRow(0)
        self._save_recents(path)
        self._project_path = path
        # autosave passa a ser DESTE projeto (antes podia sobrescrever o anterior)
        self._autosave_path = path
        self._dirty = False
        self.setWindowTitle(f"A Media Presenter | {Path(path).name}")
        return True

    def save_playlist(self):
        if self.playlist.count() == 0:
            QMessageBox.information(self, "Salvar", "Playlist vazia.")
            return False
        default = str(self._projects_dir() / "projeto_a_media_presenter.json")
        path, _ = QFileDialog.getSaveFileName(
            self, "Salvar Projeto A Media Presenter", default,
            "Projeto A Media Presenter (*.json);;Todos (*.*)"
        )
        if not path:
            return False
        if not path.lower().endswith(".json"):
            path += ".json"
        data = self._serializar_projeto()
        try:
            self._write_json_atomic(path, data)
            self._save_recents(path)
            self._autosave_path = path
            self._dirty = False
            self._project_path = path
            self.setWindowTitle(f"A Media Presenter | {Path(path).name}")
            QMessageBox.information(self, "Salvar", f"Projeto salvo:\n{path}")
            return True
        except Exception as e:
            QMessageBox.critical(self, "Erro", str(e))
            return False

    def load_playlist(self):
        # Menu com recentes + procurar
        menu = QMenu(self)
        recents = self._load_recents()
        if recents:
            menu.addSection("Projetos recentes")
            for p in recents:
                act = menu.addAction(Path(p).name)
                act.setToolTip(p)
                act.setData(p)
            menu.addSeparator()
        act_browse = menu.addAction("📂 Procurar projeto…")
        act_browse.setData(None)
        chosen = menu.exec(self.load_btn.mapToGlobal(self.load_btn.rect().bottomLeft()))
        if chosen is None:
            return
        path = chosen.data()
        if path is None:
            path, _ = QFileDialog.getOpenFileName(
                self, "Abrir Projeto A Media Presenter",
                str(self._projects_dir()),
                "Projeto A Media Presenter (*.json);;Todos (*.*)"
            )
        if not path:
            return
        self._abrir_projeto_arquivo(path)

    # ---------- LEGENDAS / STT ----------
    # ---------- LEGENDAS (Vosk offline) ----------
    def stt_refresh_monitors(self):
        try:
            cur = self.stt_monitor.currentData()
            self.stt_monitor.clear()
            screens = list(QGuiApplication.screens() or [])
            primary = QGuiApplication.primaryScreen()
            studio_scr = None
            try:
                studio_scr = self.screen()
            except Exception:
                pass
            first_ext = None
            for i, s in enumerate(screens):
                try:
                    name = s.name() or f"Monitor {i+1}"
                    g = s.geometry()
                    tag = f"{g.width()}x{g.height()}"
                except Exception:
                    name, tag = f"Monitor {i+1}", ""
                is_mod = (primary is not None and s is primary) or (studio_scr is not None and s is studio_scr)
                label = f"{i+1}: {name} {tag}  " + ("[moderador]" if is_mod else "[externo]")
                if not is_mod and first_ext is None:
                    first_ext = i
                self.stt_monitor.addItem(label, i)
            target = first_ext if first_ext is not None else (cur if cur is not None else 0)
            for j in range(self.stt_monitor.count()):
                if self.stt_monitor.itemData(j) == target:
                    self.stt_monitor.setCurrentIndex(j)
                    break
        except Exception as e:
            print("[stt monitors]", e)

    def _stt_resolve_output_monitor(self, idx):
        screens = list(QGuiApplication.screens() or [])
        if not screens:
            return 0
        try:
            idx = max(0, min(int(idx), len(screens) - 1))
        except Exception:
            idx = 0
        primary = QGuiApplication.primaryScreen()
        studio_scr = None
        try:
            studio_scr = self.screen()
        except Exception:
            pass

        def _mod(i):
            try:
                s = screens[i]
            except Exception:
                return True
            if primary is not None and s is primary:
                return True
            if studio_scr is not None and s is studio_scr:
                return True
            return False

        if not _mod(idx):
            return idx
        for i in range(len(screens)):
            if not _mod(i):
                return i
        return idx

    def stt_refresh_mics(self):
        try:
            cur = self.stt_mic.currentData()
            self.stt_mic.clear()
            self.stt_mic.addItem("Padrão do sistema", -1)
            for idx, label in SttWorker.list_mics():
                self.stt_mic.addItem(label, idx)
            if cur is not None:
                for j in range(self.stt_mic.count()):
                    if self.stt_mic.itemData(j) == cur:
                        self.stt_mic.setCurrentIndex(j)
                        break
        except Exception as e:
            print("[stt mics]", e)

    def stt_refresh_models(self):
        try:
            cur = self.stt_model.currentData()
            self.stt_model.clear()
            found = find_vosk_model_dirs()
            if not found:
                self.stt_model.addItem("(nenhum modelo — veja dica abaixo)", "")
            for p in found:
                self.stt_model.addItem(p.name, str(p))
            if cur:
                for j in range(self.stt_model.count()):
                    if self.stt_model.itemData(j) == cur:
                        self.stt_model.setCurrentIndex(j)
                        break
        except Exception as e:
            print("[stt models]", e)

    def stt_download_model(self):
        """Baixa o modelo PT automaticamente (thread para nao travar a UI)."""
        self.lbl_stt_status.setText("Baixando modelo…")
        self.btn_stt_get_model.setEnabled(False)

        class _DL(QThread):
            ok = Signal(object)
            err = Signal(str)
            prog = Signal(str)

            def run(self):
                try:
                    def cb(msg):
                        self.prog.emit(str(msg))
                    path = download_vosk_pt_model(progress_cb=cb)
                    if path is None:
                        self.err.emit("Download ok, mas pasta do modelo nao encontrada.")
                    else:
                        self.ok.emit(path)
                except Exception as e:
                    self.err.emit(str(e))

        self._stt_dl = _DL(self)
        self._stt_dl.prog.connect(lambda m: self.lbl_stt_status.setText(m))
        self._stt_dl.ok.connect(self._stt_on_model_downloaded)
        self._stt_dl.err.connect(self._stt_on_model_download_fail)
        self._stt_dl.start()

    def _stt_on_model_downloaded(self, path):
        self.btn_stt_get_model.setEnabled(True)
        self.stt_refresh_models()
        try:
            sp = str(path)
            for j in range(self.stt_model.count()):
                if self.stt_model.itemData(j) == sp or self.stt_model.itemText(j) == Path(sp).name:
                    self.stt_model.setCurrentIndex(j)
                    break
        except Exception:
            pass
        self.lbl_stt_status.setText(f"Modelo pronto: {Path(str(path)).name}")
        try:
            QMessageBox.information(
                self, "Legendas",
                "Modelo instalado com sucesso:\n" + str(path) + "\n\nAgora clique em Capturar.",
            )
        except Exception:
            pass

    def _stt_on_model_download_fail(self, err):
        self.btn_stt_get_model.setEnabled(True)
        self.lbl_stt_status.setText("Falha no download")
        try:
            QMessageBox.warning(
                self, "Legendas",
                "Nao foi possivel baixar o modelo.\n\n"
                "Rode INSTALAR_LEGENDAS_OFFLINE.bat\n"
                "ou baixe em alphacephei.com/vosk/models\n\n" + str(err),
            )
        except Exception:
            print("[stt dl]", err)

    def stt_on_speed(self, v):
        try:
            self.lbl_stt_speed.setText(str(int(v)))
        except Exception:
            pass
        self.stt_apply_style()

    def stt_on_tv_mode(self, checked):
        try:
            self.stt_pvw.set_tv_mode(bool(checked), 2)
        except Exception:
            pass
        try:
            if self._stt_proj is not None:
                self._stt_proj.set_tv_mode(bool(checked), 2)
        except Exception:
            pass

    def stt_vocab_list(self):
        try:
            raw = self.stt_vocab.text() or ""
        except Exception:
            return []
        return [p.strip() for p in raw.replace(";", ",").split(",") if p.strip()]

    def stt_start(self):
        if getattr(self, "_stt_worker", None) is not None and self._stt_worker.isRunning():
            self.lbl_stt_status.setText("Já capturando…")
            return
        mic = None
        try:
            mic = self.stt_mic.currentData()
            if mic is not None and int(mic) < 0:
                mic = None
        except Exception:
            mic = None
        model = None
        try:
            model = self.stt_model.currentData() or None
            if model == "":
                model = None
        except Exception:
            pass
        self._stt_worker = SttWorker(parent=self)
        self._stt_worker.configure(
            lang=self.stt_lang.currentData() or "pt-BR",
            device_index=mic,
            vocab=self.stt_vocab_list(),
            model_path=model,
        )
        self._stt_worker.text_ready.connect(self.stt_on_text)
        self._stt_worker.partial_ready.connect(self.stt_on_partial)
        self._stt_worker.status.connect(self.stt_on_status)
        self._stt_worker.failed.connect(self.stt_on_fail)
        self._stt_srt_path = None  # 2ª sessão sem SRT não continua no arquivo antigo
        try:
            if self.stt_srt.isChecked():
                base = Path.home() / "Documents" / "A_Media_Presenter" / "legendas"
                base.mkdir(parents=True, exist_ok=True)
                self._stt_srt_path = base / f"legenda_{time.strftime('%Y%m%d_%H%M%S')}.srt"
                self._stt_srt_t0 = time.time()
                self._stt_srt_idx = 0
        except Exception:
            self._stt_srt_path = None
        # timer que entrega legendas com delay (antes _stt_flush_delay nunca rodava)
        if getattr(self, "_stt_delay_timer", None) is None:
            self._stt_delay_timer = QTimer(self)
            self._stt_delay_timer.setInterval(200)
            self._stt_delay_timer.timeout.connect(self._stt_flush_delay)
        self._stt_delay_timer.start()
        self._stt_worker.start()
        self.lbl_stt_status.setText("Iniciando Vosk…")

    def stt_stop(self):
        try:
            if getattr(self, "_stt_delay_timer", None) is not None:
                self._stt_delay_timer.stop()
        except Exception as e:
            print("[stt delay timer]", e)
        try:
            if getattr(self, "_stt_worker", None) is not None:
                self._stt_worker.stop()
                self._stt_worker.wait(1200)
        except Exception:
            pass
        self._stt_worker = None
        self.lbl_stt_status.setText("Parado")

    def stt_clear(self):
        try:
            self.stt_pvw.clear_lines()
        except Exception:
            pass
        try:
            if self._stt_proj is not None:
                self._stt_proj.clear_lines()
        except Exception:
            pass
        self._stt_delay_queue = []
        try:
            self.stt_edit.clear()
        except Exception:
            pass

    def stt_on_partial(self, text: str):
        text = (text or "").strip()
        if not text:
            return
        try:
            self.stt_pvw.set_partial(text)
        except Exception:
            pass
        try:
            if self._stt_proj is not None and self._stt_proj.isVisible():
                if not (getattr(self, "btn_stt_hold", None) and self.btn_stt_hold.isChecked()):
                    delay = int(self.stt_delay.value()) if hasattr(self, "stt_delay") else 0
                    if delay <= 0:
                        self._stt_proj.set_partial(text)
        except Exception:
            pass
        try:
            if not self.stt_edit.hasFocus():
                self.stt_edit.setText(text)
        except Exception:
            pass

    def stt_on_text(self, text: str):
        text = (text or "").strip()
        if not text:
            return
        self._stt_last_text = text
        try:
            if not self.stt_edit.hasFocus():
                self.stt_edit.setText(text)
        except Exception:
            pass
        try:
            self.stt_pvw.push_text(text)
        except Exception:
            pass
        try:
            self._stt_write_srt(text)
        except Exception:
            pass
        try:
            if self.btn_stt_hold.isChecked():
                return
        except Exception:
            pass
        delay = 0
        try:
            delay = int(self.stt_delay.value())
        except Exception:
            pass
        if delay <= 0:
            self._stt_send_to_proj(text)
        else:
            self._stt_delay_queue.append((time.time() + delay, text))

    def _stt_flush_delay(self):
        if not getattr(self, "_stt_delay_queue", None):
            return
        now = time.time()
        keep = []
        for when, text in self._stt_delay_queue:
            if when <= now:
                self._stt_send_to_proj(text)
            else:
                keep.append((when, text))
        self._stt_delay_queue = keep

    def _stt_send_to_proj(self, text: str):
        try:
            if self._stt_proj is not None and self._stt_proj.isVisible():
                self._stt_proj.push_text(text)
        except Exception:
            pass

    def _stt_write_srt(self, text: str):
        path = getattr(self, "_stt_srt_path", None)
        t0 = getattr(self, "_stt_srt_t0", None)
        if not path or t0 is None:
            return
        idx = int(getattr(self, "_stt_srt_idx", 0) or 0) + 1
        self._stt_srt_idx = idx
        rel = max(0.0, time.time() - t0)
        end = rel + max(1.2, min(5.0, 0.3 * max(1, len(text.split()))))

        def _fmt(sec):
            h = int(sec // 3600)
            m = int((sec % 3600) // 60)
            s = int(sec % 60)
            ms = int((sec - int(sec)) * 1000)
            return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"{idx}\n{_fmt(rel)} --> {_fmt(end)}\n{text}\n\n")
        except Exception as e:
            print("[srt]", e)

    def stt_apply_edit(self):
        try:
            text = (self.stt_edit.text() or "").strip()
        except Exception:
            return
        if not text:
            return
        # correção também vale p/ legenda ainda na fila do delay
        try:
            if getattr(self, "_stt_delay_queue", None):
                when, _old = self._stt_delay_queue[-1]
                self._stt_delay_queue[-1] = (when, text)
        except Exception as e:
            print("[stt apply queue]", e)
        try:
            self.stt_pvw.replace_last(text)
        except Exception:
            pass
        try:
            if self._stt_proj is not None and self._stt_proj.isVisible():
                self._stt_proj.replace_last(text)
        except Exception:
            pass

    def stt_on_status(self, msg: str):
        try:
            self.lbl_stt_status.setText(str(msg))
        except Exception:
            pass

    def stt_on_fail(self, err: str):
        self.lbl_stt_status.setText("Erro")
        try:
            QMessageBox.warning(self, "Legendas / Microfone", err)
        except Exception:
            print("[stt]", err)
        self.stt_stop()

    def stt_apply_style(self, *_):
        px = int(self.stt_font_spin.value())
        fam = "Segoe UI"
        try:
            fam = self.stt_font_family.currentText() or fam
        except Exception:
            pass
        speed = 42.0
        try:
            speed = float(self.stt_speed.value())
        except Exception:
            pass
        tv = True
        try:
            tv = bool(self.stt_tv_mode.isChecked())
        except Exception:
            pass
        kw = dict(fg=self._stt_fg, bg=self._stt_bg, font_px=px, font_family=fam, scroll_speed=speed, box=True)
        try:
            self.stt_pvw.set_style(**kw)
            self.stt_pvw.set_tv_mode(tv, 2)
        except Exception:
            pass
        try:
            if self._stt_proj is not None:
                self._stt_proj.set_style(**kw)
                self._stt_proj.set_tv_mode(tv, 2)
        except Exception:
            pass

    def stt_pick_fg(self):
        c = QColorDialog.getColor(self._stt_fg, self, "Cor do texto")
        if c.isValid():
            self._stt_fg = c
            self.stt_apply_style()

    def stt_pick_bg(self):
        c = QColorDialog.getColor(self._stt_bg, self, "Cor do fundo")
        if c.isValid():
            self._stt_bg = c
            self.stt_apply_style()

    def stt_project(self):
        self.stt_refresh_monitors()
        idx = self.stt_monitor.currentData()
        if idx is None:
            idx = 0
        idx = self._stt_resolve_output_monitor(idx)
        try:
            for j in range(self.stt_monitor.count()):
                if self.stt_monitor.itemData(j) == idx:
                    self.stt_monitor.setCurrentIndex(j)
                    break
        except Exception:
            pass
        try:
            if self._stt_proj is None:
                self._stt_proj = CaptionProjectionWindow(self)
            self.stt_apply_style()
            self._stt_proj.move_to_monitor(int(idx))
            self.lbl_stt_status.setText(f"Projetando → monitor {int(idx)+1}")
        except Exception as e:
            QMessageBox.warning(self, "Legendas", f"Falha ao projetar:\n{e}")

    def stt_close_projection(self):
        try:
            if self._stt_proj is not None:
                self._stt_proj.close()
        except Exception:
            pass
        self._stt_proj = None
        self.lbl_stt_status.setText("Projeção fechada")

    # =========================================================================
    # LEGENDA / AVISO — projeção independente (ideia do A Media Cronômetro)
    # =========================================================================
    def _aviso_refresh_monitors(self):
        """Lista monitores: prioriza TELÃO/externo; marca o PC do moderador."""
        try:
            prev = None
            try:
                prev = self.combo_aviso_mon.currentData()
            except Exception:
                prev = None
            self.combo_aviso_mon.clear()
            screens = list(QGuiApplication.screens() or [])
            primary = QGuiApplication.primaryScreen()
            preferred = None
            for i, sc in enumerate(screens):
                try:
                    g = sc.geometry()
                    name = sc.name() if hasattr(sc, "name") else f"Monitor {i+1}"
                    if sc is primary:
                        tag = " · PC moderador"
                    else:
                        tag = " · TELÃO"
                        if preferred is None:
                            preferred = i
                    self.combo_aviso_mon.addItem(
                        f"{i+1}: {name} {g.width()}×{g.height()}{tag}", i
                    )
                except Exception:
                    self.combo_aviso_mon.addItem(f"Monitor {i+1}", i)
            if self.combo_aviso_mon.count() == 0:
                self.combo_aviso_mon.addItem("Monitor 1", 0)
                return
            # restaura escolha válida; senão cai no primeiro telão (nunca o PC se houver outro)
            target = prev if prev is not None else preferred
            if target is None:
                target = 0
            # se o alvo for o PC e existir telão, troca
            try:
                if screens and primary is not None:
                    if 0 <= int(target) < len(screens) and screens[int(target)] is primary and preferred is not None:
                        target = preferred
            except Exception:
                pass
            for j in range(self.combo_aviso_mon.count()):
                if self.combo_aviso_mon.itemData(j) == target:
                    self.combo_aviso_mon.setCurrentIndex(j)
                    break
            else:
                if preferred is not None:
                    for j in range(self.combo_aviso_mon.count()):
                        if self.combo_aviso_mon.itemData(j) == preferred:
                            self.combo_aviso_mon.setCurrentIndex(j)
                            break
        except Exception as e:
            print("[aviso monitors]", e)


    def _aviso_live_text(self):
        try:
            self.aviso_text = self.edit_aviso.toPlainText()
        except Exception:
            return
        try:
            self.aviso_preview.update()
        except Exception:
            pass
        if getattr(self, "chk_aviso_live", None) and self.chk_aviso_live.isChecked():
            if (self.aviso_text or "").strip():
                # se já há saída aberta, mantém ativo
                if self.aviso_outputs:
                    self.aviso_active = True
            for w in list(self.aviso_outputs.values()):
                try:
                    w.update()
                except Exception:
                    pass
        try:
            if (self.aviso_text or "").strip():
                self.lbl_aviso_status.setText("Aviso · editando")
        except Exception:
            pass

    def _aviso_live_font(self, v):
        try:
            self.aviso_font = int(v)
        except Exception:
            pass
        try:
            self.aviso_preview.update()
        except Exception:
            pass
        for w in list(getattr(self, "aviso_outputs", {}).values()):
            try:
                w.update()
            except Exception:
                pass

    def _aviso_pick_color(self):
        c = QColorDialog.getColor(QColor(self.aviso_color), self, "Cor do aviso")
        if c.isValid():
            self.aviso_color = c.name()
            self.btn_aviso_color.setStyleSheet(
                f"background:{c.name()}; color:#111; font-weight:800;"
            )
            try:
                self.aviso_preview.update()
            except Exception:
                pass
            for w in list(self.aviso_outputs.values()):
                try:
                    w.update()
                except Exception:
                    pass

    def _aviso_lang_code(self):
        try:
            return self.combo_aviso_lang.currentData() or getattr(self, "aviso_lang", "pt") or "pt"
        except Exception:
            return getattr(self, "aviso_lang", "pt") or "pt"

    def _aviso_list_for_lang(self, code=None):
        code = code or self._aviso_lang_code()
        if not isinstance(self.aviso_presets, dict):
            old = self.aviso_presets if isinstance(self.aviso_presets, list) else []
            self.aviso_presets = {"pt": list(old)}
        if code not in self.aviso_presets:
            self.aviso_presets[code] = []
        return self.aviso_presets[code]

    def _on_aviso_lang_changed(self, *_):
        code = self._aviso_lang_code()
        self.aviso_lang = str(code)
        self._aviso_refresh_preset_combo()
        try:
            self.lbl_aviso_status.setText(f"Aviso · idioma {code}")
        except Exception:
            pass

    def _aviso_load_presets_file(self):
        try:
            p = self._aviso_presets_path
            if p.is_file():
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self.aviso_presets = {
                        str(k): [str(x) for x in (v or []) if str(x).strip()]
                        for k, v in data.items()
                        if isinstance(v, list)
                    }
                elif isinstance(data, list):
                    self.aviso_presets = {"pt": [str(x) for x in data if str(x).strip()]}
                else:
                    self.aviso_presets = {}
            if not isinstance(self.aviso_presets, dict):
                self.aviso_presets = {}
            self._aviso_refresh_preset_combo()
        except Exception as e:
            print("[aviso presets]", e)

    def _aviso_save_presets_file(self):
        try:
            p = self._aviso_presets_path
            p.parent.mkdir(parents=True, exist_ok=True)
            if not isinstance(self.aviso_presets, dict):
                self.aviso_presets = {"pt": list(self.aviso_presets or [])}
            p.write_text(json.dumps(self.aviso_presets, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            print("[aviso save]", e)

    def _aviso_refresh_preset_combo(self):
        try:
            self.combo_aviso_preset.clear()
            lst = self._aviso_list_for_lang()
            for i, txt in enumerate(lst):
                label = txt.replace("\n", " · ")
                if len(label) > 60:
                    label = label[:57] + "…"
                self.combo_aviso_preset.addItem(f"{i+1}. {label}", i)
        except Exception:
            pass

    def _aviso_save_preset(self):
        try:
            txt = (self.edit_aviso.toPlainText() or "").strip()
        except Exception:
            txt = ""
        if not txt:
            return
        lst = self._aviso_list_for_lang()
        lst.append(txt)
        self._aviso_save_presets_file()
        self._aviso_refresh_preset_combo()
        try:
            self.lbl_aviso_status.setText(f"Frase salva ({len(lst)})")
        except Exception:
            pass

    def _aviso_load_preset(self):
        try:
            i = self.combo_aviso_preset.currentData()
            if i is None:
                return
            lst = self._aviso_list_for_lang()
            txt = lst[int(i)]
            self.edit_aviso.setPlainText(txt)
            self.aviso_text = txt
            try:
                self.aviso_preview.update()
            except Exception:
                pass
        except Exception as e:
            print("[aviso load]", e)

    def _aviso_del_preset(self):
        try:
            i = self.combo_aviso_preset.currentData()
            if i is None:
                return
            i = int(i)
            lst = self._aviso_list_for_lang()
            if 0 <= i < len(lst):
                lst.pop(i)
                self._aviso_save_presets_file()
                self._aviso_refresh_preset_combo()
        except Exception as e:
            print("[aviso del]", e)

    def _aviso_send_telao(self):
        """Projeta o aviso no monitor escolhido — independente do PGM/TELÃO de mídia."""
        try:
            self.aviso_text = self.edit_aviso.toPlainText()
            self.aviso_font = int(self.spin_aviso_font.value())
        except Exception as e:
            print("[aviso text]", e)
        if not (self.aviso_text or "").strip():
            try:
                self.lbl_aviso_status.setText("Digite um texto antes de projetar")
            except Exception:
                pass
            return
        try:
            idx = self.combo_aviso_mon.currentData()
            if idx is None:
                idx = 0
            idx = int(idx)
        except Exception:
            idx = 0
        # Nunca mandar para o PC do moderador se existir telão/externo
        try:
            screens = list(QGuiApplication.screens() or [])
            primary = QGuiApplication.primaryScreen()
            if screens and primary is not None and 0 <= idx < len(screens) and screens[idx] is primary:
                ext = None
                for i, sc in enumerate(screens):
                    if sc is not primary:
                        ext = i
                        break
                if ext is not None:
                    idx = ext
                    for j in range(self.combo_aviso_mon.count()):
                        if self.combo_aviso_mon.itemData(j) == idx:
                            self.combo_aviso_mon.setCurrentIndex(j)
                            break
        except Exception:
            pass

        self.aviso_active = True
        self.aviso_blackout = False
        try:
            self.btn_aviso_blackout.blockSignals(True)
            self.btn_aviso_blackout.setChecked(False)
            self.btn_aviso_blackout.setText("Blackout")
            self.btn_aviso_blackout.blockSignals(False)
        except Exception:
            pass
        key = f"av_{idx}"
        old = self.aviso_outputs.pop(key, None)
        if old is not None:
            try:
                old.close()
            except Exception:
                pass
        try:
            w = AvisoOutputWindow(self)
            w.set_blackout(False)
            w.show_on_screen(idx, fullscreen=True)
            self.aviso_outputs[key] = w
            try:
                w.raise_()
            except Exception:
                pass
            self.lbl_aviso_status.setText(
                f"Aviso no TELÃO / monitor {idx + 1}  ·  ESC para fechar (não usa o PC do moderador)"
            )
            try:
                self.aviso_preview.update()
            except Exception:
                pass
        except Exception as e:
            print("[aviso project]", e)
            try:
                self.lbl_aviso_status.setText(f"Falha ao projetar: {e}")
            except Exception:
                pass

    def _aviso_hide(self):
        self.aviso_active = False
        for w in list(self.aviso_outputs.values()):
            try:
                w.update()
            except Exception:
                pass
        try:
            self.aviso_preview.update()
            self.lbl_aviso_status.setText("Aviso oculto (saída ainda aberta)")
        except Exception:
            pass

    def _aviso_toggle_blackout(self, on):
        self.aviso_blackout = bool(on)
        for w in list(self.aviso_outputs.values()):
            try:
                w.set_blackout(self.aviso_blackout)
            except Exception:
                pass
        try:
            self.btn_aviso_blackout.setText("Mostrar" if on else "Blackout")
            self.aviso_preview.update()
        except Exception:
            pass

    def _aviso_close_outputs(self):
        for w in list(self.aviso_outputs.values()):
            try:
                w.close()
            except Exception:
                pass
        self.aviso_outputs.clear()
        self.aviso_active = False
        self.aviso_blackout = False
        try:
            self.btn_aviso_blackout.blockSignals(True)
            self.btn_aviso_blackout.setChecked(False)
            self.btn_aviso_blackout.setText("Blackout")
            self.btn_aviso_blackout.blockSignals(False)
            self.aviso_preview.update()
            self.lbl_aviso_status.setText("Saída de aviso fechada")
        except Exception:
            pass


    def mostrar_autor(self):
        texto = (
            "<h2 style='color:#ff8c00;'>Alan Hércules Alves Ferreira</h2>"
            "<p style='color:#AEB6C2;'>A Media Presenter — 2026</p>"
            "<hr>"
            "<p>Instagram: <b>@alan.coruja</b></p>"
            "<p>TikTok: <b>@corujaxsoundentertainmen</b></p>"
        )
        box = QMessageBox(self)
        box.setWindowTitle("Autor — A Media Presenter")
        box.setTextFormat(Qt.RichText)
        box.setText(texto)
        box.setStyleSheet(
            "QMessageBox { background:#12081f; }"
            "QLabel { color:#eee; min-width:320px; }"
            "QPushButton { background:#4a235a; color:#ff8c00; border:1px solid #7b2cbf;"
            " border-radius:6px; padding:6px 14px; font-weight:bold; }"
        )
        box.exec()

    def _still_pixmap_for(self, ref, max_w=1920):
        kind = media_kind(ref)
        base, page = split_media_ref(ref)
        if kind == "image":
            # EXIF de orientação (foto de celular em pé): sem isto a
            # foto aparece deitada no PVW/PGM e no crossfade.
            reader = QImageReader(base)
            try:
                reader.setAutoTransform(True)
            except Exception:
                pass
            img = reader.read()
            pix = QPixmap.fromImage(img) if not img.isNull() else QPixmap(base)
            if pix.isNull():
                return pix
            # limita decodificação pesada em fotos 4K+ no PVW
            if max_w and pix.width() > max_w:
                return pix.scaledToWidth(int(max_w), Qt.SmoothTransformation)
            return pix
        if kind in ("pdf", "slide"):
            return render_pdf_page(base, page or 0, max_w=max_w or 1920)
        return QPixmap()

    def _pvw_force_pause(self):
        """Mantém PVW pausado após load da playlist (não autoplay).

        Com PVW vivo ligado, não pausa: o Preview é input vivo.
        """
        try:
            if getattr(self, "pvw", None) is None:
                return
            if self._pvw_should_live():
                return
            self.pvw.pause()
        except Exception as e:
            print("[pvw pause]", e)

    def _restore_prev_pgm_to_pvw(self, path):
        """vMix: devolve a mídia que saiu do PGM para o PVW (Studio only)."""
        try:
            if getattr(self, "modo_ppt", False):
                return
            if path:
                self.load_pvw(path)
        except Exception as e:
            print("[restore pvw]", e)

    def load_pvw(self, path):
        """Carrega mídia no Preview — otimizado para troca rápida na playlist."""
        if getattr(self, "_comp_transition", False):
            # trocar o PVW no meio do fade trocaria a textura B sob o
            # shader e dessincronizaria áudio/papéis: completa já no
            # alvo e carrega a nova mídia logo depois.
            try:
                self._comp_widget.finish_now()
            except Exception:
                pass
            QTimer.singleShot(80, lambda p=path: self.load_pvw(p))
            return
        kind = media_kind(path)
        if kind in ("crono", "crono_pip"):
            self._apply_crono_to_deck("pvw", path, pip=(kind == "crono_pip"))
            return
        if kind == "camera":
            name = str(path).replace("cam://", "")
            try:
                for i in range(self.combo_camera.count()):
                    if self.combo_camera.itemText(i) == name:
                        self.combo_camera.setCurrentIndex(i)
                        break
            except Exception as e:
                print("[StudioWindow.load_pvw]", e)
            self.cam_send_to_pvw()
            return
        if kind in ("image", "pdf", "slide"):
            # still para PVW: resolução moderada (mais rápido que 1920)
            pix = self._still_pixmap_for(path, max_w=1280)
            if pix.isNull():
                print("[load_pvw] still ilegível:", path)
                self.pvw_state.setText("PVW: falha ao carregar " + Path(split_media_ref(path)[0]).name)
                if kind in ("pdf", "slide") and not PYMUPDF_OK:
                    QMessageBox.warning(self, "PDF", "Instale: pip install pymupdf")
                return
            try:
                self.pvw.pause()
            except Exception as e:
                print("[pvw pause]", e)
            fmt = "source"
            try:
                fmt = self._media_format_of(path)
            except Exception:
                fmt = "source"
            try:
                pix = self._format_pixmap_for_mode(pix, fmt)
            except Exception as e:
                print("[pvw format]", e)
            still_mode = "stretch" if fmt == "stretch" else "fit"
            try:
                self.pvw_aspect.set_still_mode(still_mode)
            except Exception as e:
                print("[StudioWindow.load_pvw]", e)
            self.pvw_aspect.show_still(pix)
            self.pvw_path = path
            self.pvw_kind = kind
            icon = {"image": "🖼", "pdf": "📄", "slide": "📑"}.get(kind, "")
            name = Path(split_media_ref(path)[0]).name
            pg = split_media_ref(path)[1]
            label = f"{icon} {name}" + (f"  p.{pg+1}" if pg is not None else "")
            self.pvw_file.setText(label)
            self.pvw_state.setText("PVW: " + label)
            self._update_marks_labels(path)
            self.update_deck_borders()
            try:
                self._inputs_schedule_format("pvw", fmt)
            except Exception as e:
                print("[StudioWindow.load_pvw]", e)
            return
        if kind != "video":
            print("[load_pvw] tipo não suportado:", kind, path)
            self.pvw_state.setText("PVW: mídia não suportada")
            return
        # troca rápida: se já está carregando, só guarda o último pedido
        if getattr(self, "_loading_pvw", False):
            self._pending_pvw_path = path
            return
        self._loading_pvw = True
        self._pending_pvw_path = None
        try:
            self.pvw_aspect.show_video()
            # label imediato (feedback visual antes do decode)
            self.pvw_path = path
            self.pvw_kind = "video"
            try:
                # readahead sem bloquear/pausar (v3.2.0); PVW vivo
                # tocando é quem mantém o decoder quente
                self.pvw.warm_buffer(min_secs=2.0)
                comp = getattr(self, "_comp_widget", None)
                if comp is not None and self._comp_active:
                    comp.note_media_changed("b")
            except Exception as e:
                print("[StudioWindow.load_pvw]", e)
            self.pvw_file.setText(Path(path).name)
            self.pvw_state.setText("PVW: " + Path(path).name + "  […]")
            ok = self.pvw.load(path, autoplay=False)
            if ok:
                self._update_marks_labels(path)
                self.update_deck_borders()
                marks = self._get_marks(path)
                at = marks.get("in") if marks.get("in") is not None else 0
                if self._pvw_should_live():
                    # v3.1.0 PVW vivo (vMix): toca mudo em loop IN→OUT,
                    # decoder quente p/ o TAKE não engasgar nos 1ºs quadros
                    self.pvw.set_time(int(at or 0))
                    self.pvw.play()
                    self.pvw_state.setText(
                        "PVW: " + Path(path).name + "  [VIVO]")
                else:
                    self.pvw.show_first_frame(at_ms=at or 0)
                    self.pvw_state.setText(
                        "PVW: " + Path(path).name + "  [PAUSADO]")
                    # um reforço de pause (após o settle do first_frame)
                    QTimer.singleShot(120, lambda: self._pvw_force_pause())
                try:
                    self._apply_pvw_monitor_audio() if hasattr(self, "_apply_pvw_monitor_audio") else self.pvw.set_muted(self.pvw_mute_btn.isChecked())
                except Exception as e:
                    print("[pvw monitor audio]", e)
                # formato por mídia (SRC/WS/4:3) — isolado do sync
                try:
                    fmt = self._media_format_of(path)
                    self._inputs_schedule_format("pvw", fmt)
                except Exception as e:
                    print("[StudioWindow.load_pvw]", e)
            else:
                print("[load_pvw] deck recusou o vídeo:", path)
                self.pvw_state.setText("PVW: falha ao carregar " + Path(path).name)
        finally:
            self._loading_pvw = False
            pending = getattr(self, "_pending_pvw_path", None)
            self._pending_pvw_path = None
            if pending and pending != path:
                # só a última da rajada — sem fila longa
                QTimer.singleShot(30, lambda p=pending: self.load_pvw(p))

    def _shortcut_take_or_pvw(self):
        """Enter: na playlist só carrega PVW; fora disso faz TAKE."""
        try:
            w = QApplication.focusWidget()
            if w is not None and (w is self.playlist or self.playlist.isAncestorOf(w)):
                row = self.playlist.currentRow()
                if row >= 0:
                    it = self.playlist.item(row)
                    if it is not None:
                        path = it.data(Qt.UserRole)
                        if path:
                            self._ppt_anchor_row = row
                            self._ppt_anchor_fresh = True
                            self.load_pvw(path)
                return
        except Exception as e:
            print("[shortcut load pvw]", e)
        self.take()

    def take(self):
        if self.modo_ppt:
            return
        # TAKE/CUT durante o fader: completa já no alvo (nada vaza).
        # Recupera transição zumbi cancelando de verdade (overlay/volume),
        # não só baixando a flag como antes.
        try:
            if getattr(self, "_comp_transition", False):
                self._comp_widget.finish_now()
                return
            if getattr(self, "transition_running", False):
                eng = getattr(self, "_gpu_fader", None)
                if eng is not None and eng.active:
                    eng.finish_now()
                    return
                tr_ts = float(getattr(self, "_transition_started_ts", 0) or 0)
                if tr_ts and (time.time() - tr_ts) > 8.0:
                    self._cancel_visual_transition()
            if getattr(self, "ftb_running", False):
                ft_ts = float(getattr(self, "_ftb_started_ts", 0) or 0)
                if ft_ts and (time.time() - ft_ts) > 8.0:
                    self.ftb_running = False
                    try:
                        self.ftb_timer.stop()
                    except Exception:
                        pass
        except Exception:
            pass

        if self.transition_running or self.ftb_running:
            return
        if not self._studio_begin_op("take", min_gap=0.12):
            return
        try:
            try:
                self.setFocus(Qt.OtherFocusReason)
            except Exception:
                pass
            if not self.pvw_path:
                row = self.playlist.currentRow()
                if row >= 0:
                    try:
                        self.load_pvw(self.playlist.item(row).data(Qt.UserRole))
                    except Exception as e:
                        print("[take/cut load pvw]", e)
            if not self.pvw_path:
                return
            prev_pgm = getattr(self, "pgm_path", None)
            incoming = self.pvw_path
            transition = self.transition_combo.currentText()
            if transition == "CUT" or not prev_pgm:
                if self._comp_eligible(media_kind(incoming)):
                    # troca de papéis instantânea (prev já fica no PVW)
                    self._comp_cut_swap(incoming)
                    return
                # CUT da coluna ou 1º take sem PGM → sempre seco
                self._do_cut(incoming)
                if prev_pgm and prev_pgm != incoming:
                    try:
                        QTimer.singleShot(40, lambda p=prev_pgm: self.load_pvw(p))
                    except Exception:
                        try:
                            self.load_pvw(prev_pgm)
                        except Exception as e:
                            print("[restore prev pvw]", e)
            else:
                # FADE/DIP no Studio/vMix: duração da barra Fade (ppt_speed)
                # Modo PPT não passa por aqui (return no início de take)
                ms = self._vmix_fade_duration_ms()
                self._start_transition(incoming, transition, ms)
        except Exception as e:
            print("[take]", e)
        finally:
            self._studio_end_op(120)

    def _vmix_fade_duration_ms(self):
        """Duração efetiva do TAKE (FADE/DIP) no Studio/vMix.

        Fonte única: barra Fade do topo (ppt_speed), compartilhada
        com o Modo PPT. v3.2.0: nunca 0 — valor inválido/zero vira
        o padrão 500 ms e o slider/label são corrigidos p/ mostrar
        o valor real usado (sem divergência UI × animação).
        """
        try:
            if hasattr(self, "ppt_speed") and self.ppt_speed is not None:
                v = int(self.ppt_speed.value())
                eff = sanitize_fade_ms(v)
                if eff != v:
                    self.ppt_speed.blockSignals(True)
                    self.ppt_speed.setValue(eff)
                    self.ppt_speed.blockSignals(False)
                    try:
                        self.ppt_speed_lbl.setText(f"{eff} ms")
                    except Exception:
                        pass
                return eff
        except Exception as e:
            print("[vmix fade ms ppt_speed]", e)
        return FADE_DEFAULT_MS

    def _studio_begin_op(self, name="op", min_gap=0.12):
        """Anti-reentrada com timeout — nunca deixa CUT/TAKE mortos."""
        now = time.time()
        last = float(getattr(self, "_studio_op_ts", 0) or 0)
        # se o lock ficou preso > 1.5s, libera
        if getattr(self, "_studio_op_lock", False):
            if now - last > 1.5:
                self._studio_op_lock = False
            else:
                return False
        if now - last < float(min_gap):
            return False
        self._studio_op_lock = True
        self._studio_op_ts = now
        # failsafe: destrava sempre
        try:
            QTimer.singleShot(2000, lambda: setattr(self, "_studio_op_lock", False))
        except Exception:
            pass
        return True

    def _studio_end_op(self, delay_ms=80):
        def _unlock():
            self._studio_op_lock = False
        try:
            self._pgm_telao_pushing = False
        except Exception:
            pass
        try:
            QTimer.singleShot(int(delay_ms), _unlock)
        except Exception:
            self._studio_op_lock = False

    def cut(self):
        if self.modo_ppt:
            return
        # TAKE/CUT durante o fader: completa já no alvo (nada vaza).
        # Recupera transição zumbi cancelando de verdade (overlay/volume),
        # não só baixando a flag como antes.
        try:
            if getattr(self, "_comp_transition", False):
                self._comp_widget.finish_now()
                return
            if getattr(self, "transition_running", False):
                eng = getattr(self, "_gpu_fader", None)
                if eng is not None and eng.active:
                    eng.finish_now()
                    return
                tr_ts = float(getattr(self, "_transition_started_ts", 0) or 0)
                if tr_ts and (time.time() - tr_ts) > 8.0:
                    self._cancel_visual_transition()
            if getattr(self, "ftb_running", False):
                ft_ts = float(getattr(self, "_ftb_started_ts", 0) or 0)
                if ft_ts and (time.time() - ft_ts) > 8.0:
                    self.ftb_running = False
                    try:
                        self.ftb_timer.stop()
                    except Exception:
                        pass
        except Exception:
            pass

        if self.transition_running or self.ftb_running:
            return
        if not self._studio_begin_op("cut"):
            return
        try:
            try:
                self.setFocus(Qt.OtherFocusReason)
            except Exception:
                pass
            if not self.pvw_path:
                row = self.playlist.currentRow()
                if row >= 0:
                    try:
                        self.load_pvw(self.playlist.item(row).data(Qt.UserRole))
                    except Exception as e:
                        print("[take/cut load pvw]", e)
            if not self.pvw_path:
                return
            prev_pgm = getattr(self, "pgm_path", None)
            incoming = self.pvw_path
            if self._comp_eligible(media_kind(incoming)):
                self._comp_cut_swap(incoming)
                return
            self._do_cut(incoming)
            if prev_pgm and prev_pgm != incoming and not getattr(self, "modo_ppt", False):
                try:
                    QTimer.singleShot(40, lambda p=prev_pgm: self.load_pvw(p))
                except Exception:
                    try:
                        self.load_pvw(prev_pgm)
                    except Exception as e:
                        print("[restore prev pvw]", e)
        except Exception as e:
            print("[cut]", e)
        finally:
            self._studio_end_op(100)


    def swap_pvw_pgm(self):
        if self.transition_running or self.ftb_running:
            return
        if not self.pvw_path and not self.pgm_path:
            return
        old_pvw = self.pvw_path
        old_pgm = self.pgm_path
        if old_pgm:
            self.load_pvw(old_pgm)
        if old_pvw:
            self._do_cut(old_pvw)
        self.trans_state.setText("SWAP")


    def _ftb_duration_ms(self):
        """Duração exclusiva do FTB (spin sob o botão). Fallback: transição studio."""
        try:
            if hasattr(self, "ftb_ms_spin") and self.ftb_ms_spin is not None:
                return max(100, int(self.ftb_ms_spin.value()))
        except Exception:
            pass
        try:
            return max(100, int(self.duration_spin.value()))
        except Exception:
            return 800

    def fade_to_black(self):

        """FTB toggle: 1º clique → escurece; 2º clique → restaura mídia no PGM (+TELÃO).

        Isolado do sync contínuo: só pausa/limpa durante o preto e devolve depois.
        """
        if self.transition_running:
            return
        # 2º acionamento: restaurar
        if getattr(self, "_ftb_black_active", False) and not self.ftb_running:
            self._ftb_restore_from_black()
            return
        if self.ftb_running:
            return
        # snapshot para restaurar
        try:
            self._ftb_snapshot = {
                "path": getattr(self, "pgm_path", None),
                "kind": getattr(self, "pgm_kind", None),
                "vol": int(self.pgm_vol.value() if hasattr(self, "pgm_vol") else 100),
                "time": 0,
            }
            try:
                if self.pgm_kind == "video":
                    self._ftb_snapshot["time"] = int(self.pgm.time() or 0)
            except Exception as e:
                print("[ftb snapshot]", e)
        except Exception:
            self._ftb_snapshot = {"path": getattr(self, "pgm_path", None), "kind": None, "vol": 100, "time": 0}

        if not self._ftb_snapshot.get("path") and getattr(self, "pgm_kind", None) not in (
            "video", "image", "pdf", "slide", "camera"
        ):
            try:
                if getattr(self.pgm_aspect, "_mode", "") != "still" and not self.pgm_path:
                    return
            except Exception:
                if not self.pgm_path:
                    return

        self.ftb_running = True
        self._ftb_started_ts = time.time()
        try:
            self.ftb_start_vol = int(self.pgm.get_volume() or self.pgm_vol.value() or 100)
        except Exception:
            self.ftb_start_vol = 100
        self.ftb_current_step = 0
        ms = self._ftb_duration_ms()
        self.ftb_steps = max(8, int(max(150, ms) / 33))
        self.trans_state.setText("→ FTB")
        try:
            self.ftb_btn.setEnabled(True)
        except Exception:
            pass
        self.ftb_timer.start(33)

    def _ftb_restore_from_black(self):
        """Sai do preto e recoloca a mídia no PGM (e TELÃO se aberto)."""
        snap = getattr(self, "_ftb_snapshot", None) or {}
        path = snap.get("path")
        self._ftb_black_active = False
        if getattr(self, "_comp_active", False) and self._comp_widget is not None:
            self._comp_widget.set_black(0.0)
        try:
            self.trans_state.setText("")
        except Exception:
            pass
        # limpa efeitos de opacidade
        try:
            for aspect in (self.pgm_aspect, getattr(self.output_window, "aspect", None)):
                if aspect is None:
                    continue
                for w in (getattr(aspect, "still", None), getattr(aspect, "video", None)):
                    if w is not None and w.graphicsEffect() is not None:
                        w.setGraphicsEffect(None)
        except Exception:
            pass
        if not path:
            try:
                self.set_live_status("OFFLINE")
            except Exception:
                pass
            return
        try:
            # recoloca no ar via CUT (respeita TELÃO se aberto)
            self._do_cut(path)
        except Exception as e:
            print("[ftb restore cut]", e)
            try:
                self.load_pvw(path)
                self._do_cut(path)
            except Exception as e2:
                print("[ftb restore]", e2)
        try:
            vol = int(snap.get("vol") or self.pgm_vol.value())
            self.pgm.set_volume(vol)
            if not self.pgm_mute_btn.isChecked():
                self.pgm.set_muted(False)
        except Exception as e:
            print("[audio unmute]", e)
        try:
            t0 = int(snap.get("time") or 0)
            if t0 > 200 and getattr(self, "pgm_kind", None) == "video":
                QTimer.singleShot(80, lambda: self.pgm.set_time(t0, exact=False))
                if self._telao_is_open():
                    QTimer.singleShot(100, lambda: self.output.set_time(t0, exact=False))
        except Exception:
            pass
        try:
            self.set_live_status("LIVE")
            self.trans_state.setText("FTB OFF")
        except Exception:
            pass
        try:
            self.ftb_btn.setEnabled(True)
        except Exception:
            pass

    def _ftb_step(self):

        if not self.ftb_running:
            self.ftb_timer.stop()
            return
        progress = self.ftb_current_step / max(1, self.ftb_steps)
        if getattr(self, "_comp_active", False) and self._comp_widget is not None:
            self._comp_widget.set_black(progress)
        vol = int(self.ftb_start_vol * (1.0 - progress))
        try:
            self.pgm.set_volume(max(0, vol))
        except Exception:
            pass
        # escurece still se houver
        try:
            op = max(0.0, 1.0 - progress)
            for aspect in (self.pgm_aspect, getattr(self.output_window, "aspect", None)):
                if aspect is None:
                    continue
                target = aspect.still if getattr(aspect, "_mode", "") == "still" else aspect.video
                effect = target.graphicsEffect()
                if effect is None or not isinstance(effect, QGraphicsOpacityEffect):
                    effect = QGraphicsOpacityEffect(target)
                    target.setGraphicsEffect(effect)
                effect.setOpacity(op)
        except Exception:
            pass
        if self.ftb_current_step >= self.ftb_steps:
            try:
                self.pgm.stop()
            except Exception:
                pass
            try:
                self.output.stop()
            except Exception as e:
                print("[cut stop decks]", e)
            try:
                self.pgm_aspect.clear_still()
                self.output_window.aspect.clear_still()
            except Exception:
                pass
            # restaura opacidade e volume para próximo TAKE
            try:
                for aspect in (self.pgm_aspect, getattr(self.output_window, "aspect", None)):
                    if aspect is None:
                        continue
                    for w in (getattr(aspect, "still", None), getattr(aspect, "video", None)):
                        if w is None:
                            continue
                        if w.graphicsEffect() is not None:
                            w.setGraphicsEffect(None)
            except Exception:
                pass
            try:
                self.pgm.set_volume(self.ftb_start_vol)
            except Exception:
                pass
            try:
                self.pgm_path = None
                self.pgm_kind = None
                self.pgm_file.setText("")
                self.pgm_state.setText("PGM: BLACK")
            except Exception:
                pass
            self.ftb_running = False
            self.ftb_timer.stop()
            if getattr(self, "_comp_active", False) and self._comp_widget is not None:
                self._comp_widget.set_black(0.0)
            self._ftb_black_active = True
            self.trans_state.setText("BLACK — FTB p/ restaurar")
            self.set_live_status("OFFLINE")
            self.update_deck_borders()
            try:
                self.ftb_btn.setEnabled(True)
            except Exception:
                pass
            return
        self.ftb_current_step += 1

    def _safe_telao_bind(self):
        try:
            if self.output_window.isVisible():
                self.output._bind(force=False)
        except Exception:
            pass

    def _telao_is_open(self):
        """True se o TELÃO foi aberto pelo usuário (flag + visível)."""
        try:
            if getattr(self, "_telao_user_open", False):
                return True
        except Exception:
            pass
        try:
            return bool(self.output_window.isVisible())
        except Exception:
            return False


    def _push_pgm_to_telao_clean(self, path=None):
        """ISOLADO — única rota de conteúdo PGM→TELÃO (PgmTelaoMotor). Não misturar com UI FS."""
        if self._comp_covers_pgm():
            # v3.0.0: o telão desenha a textura composta; nada a empurrar.
            self._comp_telao_gl_visible(True)
            return True
        if getattr(self, "_comp_active", False):
            self._comp_telao_gl_visible(False)
        if not self._telao_is_open():
            return False
        # Motor único (teste): não carrega 2º MPV — só rebind do mesmo player
        path = path or getattr(self, "pgm_path", None)
        if not path:
            return False
        kind = media_kind(path)
        try:
            if kind == "video":
                return bool(PgmTelaoMotor.push_video(self, path))
            if kind in ("image", "pdf", "slide"):
                pix = self._still_pixmap_for(path)
                if not pix.isNull():
                    try:
                        self.output.stop()
                    except Exception as e:
                        print("[cut stop decks]", e)
                    self.output_window.aspect.show_still(pix)
                    self.output_state.setText("TELÃO: ONLINE")
                    try:
                        self._mirror_pgm_to_all_telao_extras(path)
                    except Exception as e:
                        print("[StudioWindow._push_pgm_to_telao_clean]", e)
                    return True
        except Exception as e:
            print("[push telao]", e)
        return False


    def _sync_pgm_to_telao_if_open(self, path=None):
        """Espelha o PGM no TELÃO somente se Fullscreen já estiver aberto.
        Nunca abre a janela sozinho. Alinha tempo/rate com o PGM.
        """
        if self._comp_covers_pgm():
            self._comp_telao_gl_visible(True)
            return True
        if getattr(self, "_comp_active", False):
            self._comp_telao_gl_visible(False)
        if not self._telao_is_open():
            return False
        path = path or getattr(self, "pgm_path", None)
        if not path:
            return False
        kind = media_kind(path)
        try:
            if kind == "video":
                try:
                    if getattr(self.output_window.aspect, "_mode", "video") != "video":
                        self.output_window.aspect.show_video()
                except Exception:
                    self.output_window.aspect.show_video()
                t = 0
                try:
                    t = max(0, int(self.pgm.time() or 0))
                except Exception:
                    t = 0
                same = False
                try:
                    if getattr(self.output, "media_path", None):
                        same = (
                            split_media_ref(str(self.output.media_path))[0]
                            == split_media_ref(str(path))[0]
                        )
                except Exception:
                    same = False
                rate = float(getattr(self, "current_rate", 1.0) or 1.0)
                if same:
                    try:
                        self.output.set_rate(rate)
                        self.output.play()
                    except Exception as e:
                        log_rate_limited("StudioWindow._sync_pgm_to_telao_if_open", e)
                    ok = True
                else:
                    ok = self.output.load(path, autoplay=False, start_ms=t)
                    if ok:
                        try:
                            self.output.set_rate(rate)
                        except Exception as e:
                            log_rate_limited("StudioWindow._sync_pgm_to_telao_if_open", e)
                        self.output.play()
                if ok:
                    # um único alinhamento — evita piscada
                    QTimer.singleShot(300, lambda: self._align_output_to_pgm(hard=True))
                    self.output_state.setText("TELÃO: ONLINE")
                    self._start_pgm_telao_clock_sync()
                    try:
                        self._mirror_pgm_to_all_telao_extras(path)
                    except Exception as e:
                        log_rate_limited("StudioWindow._sync_pgm_to_telao_if_open", e)
                    try:
                        self.apply_telao_aspect(force_bind=False)
                    except Exception as e:
                        print("[telao aspect]", e)
                return bool(ok)
            if kind in ("image", "pdf", "slide"):
                pix = self._still_pixmap_for(path)
                if not pix.isNull():
                    try:
                        self.output.stop()
                    except Exception as e:
                        print("[cut stop decks]", e)
                    self.output_window.aspect.show_still(pix)
                    self.output_state.setText("TELÃO: ONLINE")
                    try:
                        self._mirror_pgm_to_all_telao_extras(path)
                    except Exception as e:
                        log_rate_limited("StudioWindow._sync_pgm_to_telao_if_open", e)
                    return True
            if kind == "camera":
                mrl, opts = self._cam_vlc_mrl()
                if mrl:
                    self.output_window.aspect.show_video()
                    self.output.load_mrl(mrl, options=opts, autoplay=True)
                    self.output_state.setText("TELÃO: ONLINE")
                    return True
        except Exception as e:
            print("[sync telao]", e)
        return False


    def _start_pgm_telao_clock_sync(self):
        """BLINDADO — relógio 120 ms; rate only (seek só na entrada)."""
        if self._comp_covers_pgm():
            return  # v3.0.0: telão desenha a mesma textura do PGM
        if not hasattr(self, "_pgm_telao_sync_timer"):
            self._pgm_telao_sync_timer = QTimer(self)
            self._pgm_telao_sync_timer.timeout.connect(self._tick_pgm_telao_sync)
        self._pgm_telao_sync_timer.setInterval(250)
        self._pgm_telao_rate_nudge = 1.0
        self._last_telao_seek_ts = 0.0
        if not self._pgm_telao_sync_timer.isActive():
            self._pgm_telao_sync_timer.start()


    def _stop_pgm_telao_clock_sync(self):
        t = getattr(self, "_pgm_telao_sync_timer", None)
        if t is not None and t.isActive():
            t.stop()
        # restaura rate do TELÃO se estava em nudge
        try:
            base = float(getattr(self, "current_rate", 1.0) or 1.0)
            if abs(float(getattr(self, "_pgm_telao_rate_nudge", 1.0)) - 1.0) > 0.001:
                self.output.set_rate(base)
            self._pgm_telao_rate_nudge = 1.0
        except Exception:
            pass

    def _align_output_to_pgm(self, hard=False):
        """LOCKED — sync PGM→TELÃO em apresentação.

        Prioridade absoluta: zero engasgo / zero frame-repeat no TELÃO.
        - Drift pequeno: nada
        - Drift médio: rate suave (±1%) com histerese (não oscila)
        - Drift grande: 1 soft seek raro (cooldown longo)
        - hard=True (entrada/CUT): 1 soft seek se preciso, sem cascata
        """
        try:
            if not self._telao_is_open():
                return
            if getattr(self, "_pgm_telao_pushing", False):
                return
            if getattr(self, "_seeking_pgm", False):
                return
            if getattr(self, "ftb_running", False) or getattr(self, "_ftb_black_active", False):
                return
            if getattr(self, "pgm_kind", None) != "video":
                return
            if not self.pgm.is_playing() and not hard:
                return
            if not PgmTelaoMotor.same_file(
                getattr(self.pgm, "media_path", None),
                getattr(self.output, "media_path", None),
            ):
                return

            pt = max(0, int(self.pgm.time() or 0))
            ot = max(0, int(self.output.time() or 0))
            drift = pt - ot  # >0 = TELÃO atrasado
            abs_d = abs(drift)
            base = float(getattr(self, "current_rate", 1.0) or 1.0)
            now = time.time()
            last = float(getattr(self, "_last_telao_seek_ts", 0) or 0)

            if hard:
                if abs_d >= 120:
                    try:
                        self.output.set_time(pt, exact=False)
                    except Exception as e:
                        log_rate_limited("StudioWindow._align_output_to_pgm", e)
                    self._last_telao_seek_ts = now
                try:
                    self.output.set_rate(base)
                except Exception as e:
                    log_rate_limited("StudioWindow._align_output_to_pgm", e)
                self._pgm_telao_rate_nudge = 1.0
                if self.pgm.is_playing():
                    try:
                        if not self.output.is_playing():
                            self.output.play()
                    except Exception as e:
                        log_rate_limited("StudioWindow._align_output_to_pgm", e)
                return

            # --- runtime (apresentação): NUNCA seek frequente ---
            # zona morta ampla = sem micro-correções que geram engasgo
            after_seek = now < float(getattr(self, "_sync_after_user_seek_until", 0) or 0)

            if abs_d < 100:
                # perfeito o bastante — rate base
                if abs(float(getattr(self, "_pgm_telao_rate_nudge", 1.0)) - 1.0) > 0.0005:
                    try:
                        self.output.set_rate(base)
                    except Exception as e:
                        log_rate_limited("StudioWindow._align_output_to_pgm", e)
                    self._pgm_telao_rate_nudge = 1.0
            elif abs_d < 450:
                # correção só por velocidade (sem seek = sem frame-repeat)
                if drift > 0:
                    nudge = 1.006 if abs_d < 200 else 1.012
                else:
                    nudge = 0.994 if abs_d < 200 else 0.988
                # após seek do usuário: um pouco mais firme
                if after_seek:
                    if drift > 0:
                        nudge = 1.010 if abs_d < 200 else 1.016
                    else:
                        nudge = 0.990 if abs_d < 200 else 0.984
                prev = float(getattr(self, "_pgm_telao_rate_nudge", 1.0) or 1.0)
                # histerese: só muda rate se diferença relevante (evita oscilação)
                if abs(prev - nudge) > 0.003:
                    self._pgm_telao_rate_nudge = nudge
                    try:
                        self.output.set_rate(base * nudge)
                    except Exception as e:
                        log_rate_limited("StudioWindow._align_output_to_pgm", e)
            elif abs_d >= 450 and (now - last) >= 3.0:
                # emergência: 1 soft seek e volta rate 1.0 (raríssimo em show)
                try:
                    self.output.set_time(pt, exact=False)
                except Exception as e:
                    log_rate_limited("StudioWindow._align_output_to_pgm", e)
                try:
                    self.output.set_rate(base)
                except Exception as e:
                    log_rate_limited("StudioWindow._align_output_to_pgm", e)
                self._pgm_telao_rate_nudge = 1.0
                self._last_telao_seek_ts = now

            if self.pgm.is_playing() and not self.output.is_playing():
                try:
                    self.output.play()
                except Exception as e:
                    log_rate_limited("StudioWindow._align_output_to_pgm", e)
        except Exception as e:
            log_rate_limited("StudioWindow._align_output_to_pgm", e)

    def _tick_pgm_telao_sync(self):






        try:
            if not self._telao_is_open():
                self._stop_pgm_telao_clock_sync()
                return
            if getattr(self, "pgm_kind", None) != "video":
                return
            if self.output.media_path and self.pgm.media_path:
                if split_media_ref(str(self.output.media_path))[0] != split_media_ref(str(self.pgm.media_path))[0]:
                    return
            if getattr(self, "_seeking_pgm", False):
                return
            if not self.pgm.is_playing():
                try:
                    if self.output.is_playing():
                        self.output.pause()
                except Exception as e:
                    log_rate_limited("StudioWindow._tick_pgm_telao_sync", e)
                return
            self._align_output_to_pgm(hard=False)
        except Exception as e:
            log_rate_limited("StudioWindow._tick_pgm_telao_sync", e)


    def _do_cut(self, path):
        self._vlc_begin_op()
        try:
            return self._do_cut_impl(path)
        finally:
            self._vlc_end_op(150)

    def _do_cut_impl(self, path):
        kind = media_kind(path)
        if kind == "camera":
            name = str(path).replace("cam://", "")
            try:
                for i in range(self.combo_camera.count()):
                    if self.combo_camera.itemText(i) == name:
                        self.combo_camera.setCurrentIndex(i)
                        break
            except Exception as e:
                print("[StudioWindow._do_cut_impl]", e)
            mrl, opts = self._cam_vlc_mrl()
            if not mrl:
                print("[cut cam] sem MRL da câmera:", path)
                self.pgm_state.setText("PGM: câmera indisponível")
                return
            self.pgm_path = path
            self.pgm_kind = "camera"
            self.pgm_file.setText(f"📷 {name}")
            self.pgm_state.setText(f"PGM: 📷 {name}")
            try:
                self.pgm_aspect.show_video()
                self.pgm.load_mrl(mrl, options=opts, autoplay=True)
                if self._telao_is_open():
                    self.output_window.aspect.show_video()
                    self.output.load_mrl(mrl, options=opts, autoplay=True)
                    self.output_state.setText("TELÃO: ONLINE")
                else:
                    self.output_state.setText("TELÃO: fechado")
            except Exception as e:
                print("[cut cam]", e)
            self.set_live_status("LIVE")
            self.update_deck_borders()
            self.mark_dirty()
            return
        if kind in ("crono", "crono_pip"):
            self._apply_crono_to_deck("pgm", path, pip=(kind == "crono_pip"))
            self.pgm_path = path
            self.pgm_kind = kind
            label = "⏱ PIP" if kind == "crono_pip" else "⏱ Cronômetro"
            self.pgm_file.setText(label)
            self.pgm_state.setText("PGM: " + label)
            try:
                self.output_state.setText("TELÃO: ONLINE" if self._telao_is_open() else "TELÃO: fechado")
            except Exception as e:
                print("[StudioWindow._do_cut_impl]", e)
            self.set_live_status("LIVE")
            self.trans_state.setText("")
            self.update_deck_borders()
            self.mark_dirty()
            return
        if kind in ("image", "pdf", "slide"):
            pix = self._still_pixmap_for(path)
            if pix.isNull():
                print("[cut] still ilegível:", path)
                self.pgm_state.setText("PGM: falha ao carregar " + Path(split_media_ref(path)[0]).name)
                return
            fmt = "source"
            try:
                fmt = self._media_format_of(path)
            except Exception:
                fmt = "source"
            try:
                pix = self._format_pixmap_for_mode(pix, fmt)
            except Exception as e:
                print("[pvw format]", e)
            still_mode = "stretch" if fmt == "stretch" else "fit"
            try:
                if getattr(self, "pgm_kind", None) == "video":
                    if getattr(self, "pgm", None) is not None:
                        self.pgm.stop()
                    if getattr(self, "output", None) is not None:
                        self.output.stop()
            except Exception as e:
                print("[cut stop decks]", e)
            try:
                self.pgm_aspect.set_still_mode(still_mode)
            except Exception as e:
                print("[StudioWindow._do_cut_impl]", e)
            self.pgm_aspect.show_still(pix)
            if self._telao_is_open():
                try:
                    self.output_window.aspect.set_still_mode(still_mode)
                    self.output_window.aspect.show_still(pix)
                except Exception:
                    try:
                        self._push_pgm_to_telao_clean(path)
                    except Exception as e:
                        print("[push telao]", e)
            self.pgm_path = path
            self.pgm_kind = kind
            icon = {"image": "🖼", "pdf": "📄", "slide": "📑"}.get(kind, "")
            name = Path(split_media_ref(path)[0]).name
            pg = split_media_ref(path)[1]
            label = f"{icon} {name}" + (f"  p.{pg+1}" if pg is not None else "")
            self.pgm_file.setText(label)
            self.pgm_state.setText("PGM: " + label)
            try:
                self.output_state.setText("TELÃO: ONLINE" if self._telao_is_open() else "TELÃO: fechado")
            except Exception as e:
                print("[StudioWindow._do_cut_impl]", e)
            self.set_live_status("LIVE")
            self.trans_state.setText("")
            self._update_marks_labels(path)
            self.update_deck_borders()
            self.mark_dirty()
            try:
                self._inputs_schedule_format("pgm", fmt)
                if self._telao_is_open():
                    self._inputs_schedule_format("output", fmt)
            except Exception as e:
                print("[StudioWindow._do_cut_impl]", e)
            return
        if kind != "video":
            print("[cut] tipo não suportado:", kind, path)
            self.pgm_state.setText("PGM: mídia não suportada")
            return
        # CUT → só PGM. TELÃO só se Fullscreen já estiver aberto (independente).
        try:
            if getattr(self.pgm_aspect, "_mode", "video") != "video":
                self.pgm_aspect.show_video()
        except Exception:
            self.pgm_aspect.show_video()
        ok_p = self.pgm.load(path, autoplay=True)
        if ok_p:
            self.pgm_path = path
            self.pgm_kind = "video"
            self.pgm_file.setText(Path(path).name)
            self.pgm_state.setText("PGM: " + Path(path).name)
            try:
                _fmt = self._media_format_of(path)
                self._inputs_schedule_format("pgm", _fmt)
                if self._telao_is_open():
                    self._inputs_schedule_format("output", _fmt)
            except Exception as e:
                print("[StudioWindow._do_cut_impl]", e)
            # Áudio do vídeo entra com o CUT (sincronizado com o play)
            vol = int(self.pgm_vol.value()) if hasattr(self, "pgm_vol") else 100
            try:
                # desmuta o PGM para o áudio do vídeo vir junto no ar
                if hasattr(self, "pgm_mute_btn"):
                    self.pgm_mute_btn.blockSignals(True)
                    self.pgm_mute_btn.setChecked(False)
                    self.pgm_mute_btn.setText("🔊")
                    try:
                        self.pgm_mute_btn.setStyleSheet("")
                    except Exception as e:
                        print("[StudioWindow._do_cut_impl]", e)
                    self.pgm_mute_btn.blockSignals(False)
            except Exception as e:
                print("[StudioWindow._do_cut_impl]", e)
            try:
                self.pgm.set_muted(False)
            except Exception as e:
                print("[audio unmute]", e)
            try:
                self.pgm.set_volume(vol)
            except Exception as e:
                print("[audio volume]", e)
            rate = float(getattr(self, "current_rate", 1.0) or 1.0)
            try:
                self.pgm.set_rate(rate)
            except Exception as e:
                print("[pgm rate]", e)
            self._apply_in_point(path)
            # NÃO reaplicar mute antigo do PGM aqui — o CUT deve trazer áudio
            try:
                self.pgm.play()
            except Exception as e:
                print("[cut play]", e)
            # reforço de áudio após o demux (mpv aplica volume/mute com delay)
            self._cut_gen = getattr(self, "_cut_gen", 0) + 1
            _gen = self._cut_gen
            def _ensure_pgm_audio(v=vol, gen=_gen, cut_path=path):
                if gen != getattr(self, "_cut_gen", 0) or self.pgm_path != cut_path:
                    return  # outro corte/pausa assumiu: não religa contra o operador
                try:
                    if hasattr(self, "pgm_mute_btn") and self.pgm_mute_btn.isChecked():
                        return
                    self.pgm.set_muted(False)
                    self.pgm.set_volume(v)
                    if not self.pgm.is_playing():
                        self.pgm.play()
                except Exception as e:
                    print("[cut audio]", e)
            try:
                QTimer.singleShot(40, _ensure_pgm_audio)
                QTimer.singleShot(120, _ensure_pgm_audio)
                QTimer.singleShot(280, _ensure_pgm_audio)
            except Exception as e:
                print("[StudioWindow._do_cut_impl]", e)
            if self._telao_is_open():
                # já no ar: espelha com 1 load/align (sem rajada)
                try:
                    self._push_pgm_to_telao_clean(path)
                    try:
                        self._start_pgm_telao_clock_sync()
                        self._ensure_telao_watchdog()
                    except Exception as e:
                        print("[telao sync]", e)
                except Exception as e:
                    print("[cut→telao]", e)
            else:
                try:
                    self.output_state.setText("TELÃO: fechado")
                except Exception as e:
                    print("[StudioWindow._do_cut_impl]", e)
            self.set_live_status("LIVE")
            self.trans_state.setText("")
            self._update_marks_labels(path)
            self.update_deck_borders()
            self.mark_dirty()
            # Stretch/Fit em vídeo (mesmo reforço já usado em imagem/PDF)
            try:
                self.apply_telao_aspect(force_bind=False)
            except Exception as e:
                print("[telao aspect]", e)
            try:
                QTimer.singleShot(120, lambda: self.apply_telao_aspect(force_bind=False))
                QTimer.singleShot(350, lambda: self.apply_telao_aspect(force_bind=False))
            except Exception as e:
                print("[telao aspect]", e)
        else:
            print("[cut] deck recusou o vídeo:", path)
            self.pgm_state.setText("PGM: falha ao carregar " + Path(path).name)


    # ============================================================
    # PÁGINAS INDEPENDENTES — Cronômetro / Download
    # ============================================================
    def eventFilter(self, watched, event):
        # Filtro da grade responsiva de Inputs.
        try:
            if watched is getattr(self, "inputs_list", None):
                if event.type() in (QEvent.Resize, QEvent.Show):
                    self._inputs_apply_responsive_grid()
        except Exception:
            pass
        return super().eventFilter(watched, event)

    # ============================================================
    # FADER GPU (v2.0.0) — adaptador Studio <-> GpuFaderEngine
    # ============================================================
    # ========================================================
    # COMPOSITOR PERMANENTE v3.0.0 (render API libmpv)
    # ========================================================
    # ---------- PVW vivo + diagnóstico (v3.1.0) ----------
    def _pvw_live_decide(self):
        """PVW vivo padrão ligado; desliga com "pvw_vivo": false no
        config.json (operador) ou AMP_PVW_VIVO=0."""
        try:
            if str(os.environ.get("AMP_PVW_VIVO", "")).strip() == "0":
                return False
            cfg = load_vmilk_config()
            op = cfg.get("operador") if isinstance(cfg, dict) else None
            if isinstance(op, dict) and op.get("pvw_vivo") is False:
                return False
            return True
        except Exception:
            return True

    def _pvw_should_live(self):
        """PVW toca continuamente (mudo) como input vivo do vMix.

        Só com o compositor ativo: no caminho clássico o fader
        decodifica o alvo por conta própria e PVW tocando só
        gastaria CPU. Pausa manual do operador e Modo PPT mandam.
        """
        return bool(
            getattr(self, "_pvw_live_enabled", True)
            and getattr(self, "_comp_active", False)
            and not getattr(self, "_pvw_operator_paused", False)
            and not getattr(self, "modo_ppt", False)
            and getattr(self, "pvw_kind", None) == "video"
            and getattr(self, "pvw", None) is not None
        )

    def _pvw_live_start(self, seek_in=True):
        """Liga o PVW vivo a partir do IN (decoder quente)."""
        if not self._pvw_should_live():
            return False
        try:
            if seek_in:
                in_ms = self._get_marks(self.pvw_path).get("in") or 0
                # seek suave (keyframe): loop do Preview não precisa
                # de frame exato e não pode travar o decoder
                self.pvw.set_time(int(in_ms), exact=False)
            self._apply_pvw_monitor_audio()
            self.pvw.play()
            return True
        except Exception as e:
            print("[pvw vivo]", e)
            return False

    def _pvw_live_tick(self):
        """Loop IN→OUT do PVW vivo (chamado do housekeeping)."""
        if not self._pvw_should_live() or self._comp_transition:
            return
        try:
            if not self.pvw.is_playing():
                if self.pvw.ended():
                    self._pvw_live_start(seek_in=True)
                else:
                    # v3.2.0: algo pausou o PVW vivo (warm antigo,
                    # load, etc.) — religa sem seek. Pausa MANUAL do
                    # operador já barra em _pvw_should_live().
                    self._apply_pvw_monitor_audio()
                    self.pvw.play()
                return
            marks = self._get_marks(self.pvw_path)
            out_ms = marks.get("out")
            pos = int(self.pvw.time() or 0)
            if out_ms and pos >= int(out_ms):
                in_ms = marks.get("in") or 0
                self.pvw.set_time(int(in_ms), exact=False)
        except Exception as e:
            log_rate_limited("pvw vivo tick", e)

    def _transition_log(self, text):
        """Registra cada transição em transicoes.log (evidência)."""
        try:
            import datetime as _dt
            d = Path.home() / "Documents" / "A_Media_Presenter"
            d.mkdir(parents=True, exist_ok=True)
            stamp = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with open(d / "transicoes.log", "a", encoding="utf-8") as fh:
                fh.write(f"[{stamp}] {text}\n")
        except Exception as e:
            print("[transicoes.log]", e)

    def _comp_log(self, text):
        """Erro/estado do compositor em arquivo p/ o Alan enviar."""
        try:
            import datetime as _dt
            d = Path.home() / "Documents" / "A_Media_Presenter"
            d.mkdir(parents=True, exist_ok=True)
            stamp = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with open(d / "compositor.log", "a", encoding="utf-8") as fh:
                fh.write(f"[{stamp}] v{APP_VERSION} {text}\n")
        except Exception as e:
            print("[compositor.log]", e)

    def _update_engine_status(self):
        """Aviso PERSISTENTE do motor na barra de status (v3.2.0:
        fallback nunca silencioso)."""
        try:
            lbl = getattr(self, "_engine_status_lbl", None)
            if lbl is None:
                lbl = QLabel("")
                lbl.setMaximumWidth(460)
                self.statusBar().addPermanentWidget(lbl)
                self._engine_status_lbl = lbl
            comp = getattr(self, "_comp_widget", None)
            if getattr(self, "_comp_active", False) and comp is not None:
                if getattr(comp, "_gl_ready", False):
                    lbl.setText("Motor: COMPOSITOR")
                    lbl.setStyleSheet("color:#46D369;font-weight:700;")
                    lbl.setToolTip("Compositor permanente ativo "
                                   "(libmpv render API). Botão DIAG p/ detalhes.")
                else:
                    lbl.setText("Motor: COMPOSITOR (iniciando…)")
                    lbl.setStyleSheet("color:#F0A020;font-weight:700;")
                    lbl.setToolTip("Aguardando contexto OpenGL; "
                                   "TAKE usa o caminho clássico até ligar.")
            else:
                reason = getattr(self, "_comp_fallback_reason", "") or "desligado"
                lbl.setText(f"⚠ Motor CLÁSSICO (fallback): {reason}")
                lbl.setStyleSheet("color:#FF7043;font-weight:800;")
                lbl.setToolTip(
                    "O compositor estilo vMix/OBS NÃO está ativo; o fade "
                    "usa o caminho clássico (mais lento). Motivo: "
                    f"{reason}. Abra o DIAG e use 'Tentar compositor'. "
                    "Log: Documentos/A_Media_Presenter/compositor.log")
        except Exception as e:
            print("[engine status]", e)

    def _comp_retry(self):
        """Tenta ligar o compositor de novo a partir do DIAG."""
        if getattr(self, "_comp_active", False):
            return True
        if self.transition_running or getattr(self, "_comp_transition", False):
            return False
        self._comp_log("retry solicitado pelo operador (DIAG)")
        pgm_path, pgm_kind = self.pgm_path, self.pgm_kind
        pvw_path = self.pvw_path
        pgm_ms = 0
        try:
            if self.pgm is not None:
                pgm_ms = int(self.pgm.time() or 0)
        except Exception:
            pass
        # decks render API novos (os atuais são wid do fallback)
        for attr, surf, name, muted in (
                ("pvw", self.pvw_surface, "PVW", True),
                ("pgm", self.pgm_surface, "PGM", False)):
            try:
                old = getattr(self, attr)
                if old is not None:
                    old.release()
            except Exception:
                pass
            try:
                setattr(self, attr, MPVDeck(
                    surf, name, muted=muted, no_audio=False,
                    render_api=True))
            except Exception as e:
                setattr(self, attr, None)
                self._comp_log(f"retry: deck {attr} falhou: {e}")
        if (self.pgm is None or self.pvw is None
                or getattr(self.pgm, "player", None) is None
                or getattr(self.pvw, "player", None) is None):
            self._comp_active = True   # p/ fallback recriar wid+recarregar
            self._comp_fallback(
                "retry: decks render API indisponíveis (vo=libmpv recusado)")
            return False
        self._comp_enabled = True
        self._comp_fallback_reason = ""
        try:
            self._comp_setup()
        except Exception as e:
            self._comp_log(f"retry: setup falhou: {e}")
            self._comp_fallback(f"retry setup: {e}")
            return False
        # recarrega mídia nos decks novos
        try:
            if pvw_path:
                self.load_pvw(pvw_path)
            if pgm_path and pgm_kind not in (None,):
                self._do_cut_impl(pgm_path)
                if pgm_kind == "video" and pgm_ms > 0 and self.pgm is not None:
                    QTimer.singleShot(
                        250, lambda ms=pgm_ms: self.pgm and self.pgm.set_time(ms))
        except Exception as e:
            print("[compositor retry reload]", e)
        self._update_engine_status()
        self._comp_log("retry: widgets criados, aguardando GL")
        return True

    def diagnostics_text(self):
        """Texto fotografável do estado do fade/compositor."""
        comp = getattr(self, "_comp_widget", None)
        lines = [f"A Media Presenter {APP_VERSION} — Diagnóstico do fade"]
        if getattr(self, "_comp_active", False) and comp is not None:
            lines.append("Motor: COMPOSITOR permanente (libmpv render API)")
            lines.append(f"Canvas: {comp._canvas[0]}x{comp._canvas[1]} · "
                         f"GL pronto: {bool(comp._gl_ready)}"
                         + (f" · {comp._gl_info}" if getattr(comp, "_gl_info", "") else ""))
            lines.append(f"Lados quentes: PGM há {comp.side_render_age_ms('a')} ms · "
                         f"PVW há {comp.side_render_age_ms('b')} ms "
                         f"(renders PGM {comp._side_render_count.get('a', 0)} · "
                         f"PVW {comp._side_render_count.get('b', 0)})")
            # Sonda de imagem (v3.2.2): luminância média das
            # texturas. Lados ~0% = mpv entrega preto; lados com
            # imagem e composta ~0% = shader; composta com imagem
            # e monitor preto = apresentação/widget.
            try:
                lum = comp.probe_luminance()
            except Exception:
                lum = {}
            def _lum_txt(v):
                return "não medido" if v is None else f"{v * 100:.0f}%"
            lines.append(
                "Imagem nas texturas (luminância média): "
                f"PGM {_lum_txt(lum.get('a'))} · "
                f"PVW {_lum_txt(lum.get('b'))} · "
                f"composta {_lum_txt(lum.get('mix'))} "
                "(0% = textura preta)")
            perr = getattr(comp, "probe_errors", {}) or {}
            if perr:
                lines.append("Sonda: " + " · ".join(
                    f"{k}: {v}" for k, v in perr.items()))
            fbo_st = getattr(comp, "fbo_status", {}) or {}
            if fbo_st:
                lines.append(
                    "FBOs: " + " · ".join(
                        f"{k}={fbo_st.get(k, '?')}"
                        for k in ("a", "b", "mix")))
            # prova do passe de mistura (v3.2.4): autoteste com
            # cores conhecidas + último desenho real do mix
            lines.append(getattr(comp, "mix_selftest",
                                 "autoteste mix: não rodou"))
            lines.append(getattr(getattr(comp, "_mix", None), "diag",
                                 "mix: sem diagnóstico"))
            if getattr(comp, "proc_missing", None):
                lines.append(
                    "getProcAddress NULL p/ libmpv (informativo, "
                    "funções opcionais): "
                    + ", ".join(comp.proc_missing[:12]))
            if getattr(comp, "gl_errors", None):
                # deduplicado, ordem preservada (v3.2.4)
                uniq = list(dict.fromkeys(comp.gl_errors))
                lines.append("Erros GL: " + " | ".join(uniq[-6:]))
            else:
                lines.append("Erros GL: nenhum registrado")
        else:
            reason = getattr(self, "_comp_fallback_reason", "") or "desligado"
            lines.append(f"Motor: CLÁSSICO (fallback) — motivo: {reason}")
            lines.append("⚠ Sem compositor o fade usa o caminho clássico "
                         "(preparação+holding = demora/desbotamento). "
                         "Use 'Tentar compositor' abaixo.")
        try:
            cfg_ms = int(self.ppt_speed.value())
            eff_ms = sanitize_fade_ms(cfg_ms)
            mode_txt = str(self.transition_combo.currentText())
        except Exception:
            cfg_ms, eff_ms, mode_txt = -1, FADE_DEFAULT_MS, "?"
        lines.append(f"Transição: {mode_txt} · barra Fade {cfg_ms} ms · "
                     f"duração efetiva do TAKE {eff_ms} ms")
        def _deck_state(deck, path):
            if deck is None or not path:
                return "sem mídia"
            try:
                return "tocando" if deck.is_playing() else "pausado"
            except Exception:
                return "?"
        lines.append(f"PVW vivo: {'ligado' if getattr(self, '_pvw_live_enabled', True) else 'desligado'}"
                     f" · PVW: {_deck_state(getattr(self, 'pvw', None), getattr(self, 'pvw_path', None))}"
                     f" · PGM: {_deck_state(getattr(self, 'pgm', None), getattr(self, 'pgm_path', None))}")
        hw = getattr(self, "_comp_hwdec_state", {}) or {}
        for name in ("PGM", "PVW"):
            st = hw.get(name)
            if st:
                lines.append(f"hwdec {name}: {st.get('current')} "
                             f"(interop {st.get('interop')})")
            else:
                lines.append(f"hwdec {name}: ainda não medido")
        if comp is not None:
            st = comp.stats
            lines.append(f"Render: {float(st.get('render_ms') or 0):.1f} ms/frame · "
                         f"apresentados {st.get('presented', 0)} · "
                         f"swaps perdidos {st.get('missed', 0)}")
            recent = frame_interval_summary(
                list(comp._swap_intervals), comp.ideal_interval_ms())
            lines.append("Intervalos recentes: "
                         + format_interval_summary(recent))
            if float(getattr(comp, "max_interval_ms", 0) or 0) > 0:
                lines.append(
                    f"Maior intervalo entre quadros: "
                    f"{comp.max_interval_ms:.0f} ms"
                    + (f" às {comp.max_interval_at}"
                       if getattr(comp, "max_interval_at", "") else ""))
            diag = comp.last_transition_diag
            if diag:
                lines.append(
                    f"Última transição: {diag.get('mode')} "
                    f"{diag.get('duration_ms')}ms"
                    f"{' manual' if diag.get('manual') else ''} · "
                    f"{'completou' if diag.get('completed') else 'voltou'} · "
                    f"parede {diag.get('wall_ms')}ms")
                lines.append("  " + format_interval_summary(diag))
                lines.append("  " + format_first_frames(diag))
                lines.append(
                    f"  motor {diag.get('engine')} · configurado "
                    f"{diag.get('configured_ms')} ms · efetivo "
                    f"{diag.get('duration_ms')} ms · clique→1º quadro "
                    f"{diag.get('first_presented_ms')} ms · total "
                    f"{diag.get('wall_ms')} ms")
                lines.append(
                    f"  PVW quente no TAKE: {diag.get('pvw_warm')} "
                    f"(render há {diag.get('pvw_render_age_ms')} ms · "
                    f"seek há {diag.get('pvw_seek_age_ms')} ms)"
                    + (f" · espera PVW {diag.get('b_wait_ms')} ms"
                       if diag.get('b_wait_ms') is not None else "")
                    + (" · TIMEOUT esperando quadro" if diag.get('b_timeout') else ""))
                lines.append(f"  render {float(diag.get('render_ms') or 0):.1f} "
                             f"ms/frame · perdidos na transição "
                             f"{diag.get('missed', 0)}")
            else:
                lines.append("Última transição: nenhuma medida ainda "
                             "(faça um TAKE e volte aqui)")
        lines.append("Logs: Documentos/A_Media_Presenter/transicoes.log · "
                     "compositor.log")
        return "\n".join(lines)

    def show_diagnostics(self):
        """Janela simples e fotografável com o diagnóstico do fade."""
        from PySide6.QtWidgets import QDialog, QPlainTextEdit, QVBoxLayout
        dlg = getattr(self, "_diag_dialog", None)
        if dlg is None:
            dlg = QDialog(self)
            dlg.setWindowTitle("Diagnóstico do fade — A Media Presenter")
            dlg.resize(720, 420)
            lay = QVBoxLayout(dlg)
            txt = QPlainTextEdit(dlg)
            txt.setReadOnly(True)
            txt.setStyleSheet(
                "font-family: Consolas, monospace; font-size: 15px;")
            lay.addWidget(txt)
            btn_row = QHBoxLayout()
            btn_refresh = QPushButton("Atualizar")
            btn_copy = QPushButton("Copiar texto")
            btn_retry = QPushButton("Tentar compositor")
            btn_retry.setToolTip(
                "Recria os decks na render API e tenta ligar o "
                "compositor de novo (erro vai p/ compositor.log)")
            btn_row.addWidget(btn_refresh)
            btn_row.addWidget(btn_copy)
            btn_row.addWidget(btn_retry)
            btn_row.addStretch(1)
            lay.addLayout(btn_row)
            dlg._txt = txt
            timer = QTimer(dlg)
            timer.setInterval(1000)
            timer.timeout.connect(
                lambda: txt.setPlainText(self.diagnostics_text()))
            dlg._timer = timer
            btn_refresh.clicked.connect(
                lambda: txt.setPlainText(self.diagnostics_text()))
            btn_copy.clicked.connect(
                lambda: QApplication.clipboard().setText(txt.toPlainText()))
            btn_retry.clicked.connect(
                lambda: (self._comp_retry(),
                         txt.setPlainText(self.diagnostics_text())))
            self._diag_dialog = dlg
        dlg._txt.setPlainText(self.diagnostics_text())
        dlg._timer.start()
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _comp_decide_enabled(self):
        """Liga/desliga o compositor. Padrão: ligado.

        Desliga com: --sem-compositor, AMP_COMPOSITOR=0, ou
        "compositor": false dentro de "operador" no config.json.
        Sem libmpv ou sem módulos OpenGL, nem tenta.
        """
        try:
            if "--sem-compositor" in sys.argv[1:]:
                self._comp_fallback_reason = "desligado por --sem-compositor"
                return False
            if str(os.environ.get("AMP_COMPOSITOR", "")).strip() == "0":
                self._comp_fallback_reason = "desligado por AMP_COMPOSITOR=0"
                return False
            if not MPV_OK:
                self._comp_fallback_reason = "libmpv indisponível"
                return False
            if not COMP_GL_OK:
                self._comp_fallback_reason = "módulos OpenGL indisponíveis"
                return False
            cfg = load_vmilk_config()
            op = cfg.get("operador") if isinstance(cfg, dict) else None
            if isinstance(op, dict) and op.get("compositor") is False:
                self._comp_fallback_reason = "desligado no config.json"
                return False
            return True
        except Exception as e:
            print("[compositor] decisão:", e)
            return False

    def _comp_setup(self):
        """Cria os widgets GL (PGM composto, PVW, TELÃO) e liga tudo."""
        comp = CompositorWidget(self, self.pgm_aspect)
        self._comp_widget = comp
        self.pgm_aspect._gl_child = comp
        self.pgm_aspect.gl_mode = True
        comp.show()
        pvw_gl = CompTextureWidget(comp, "b", self.pvw_aspect)
        self._pvw_gl = pvw_gl
        self.pvw_aspect._gl_child = pvw_gl
        self.pvw_aspect.gl_mode = True
        pvw_gl.show()
        telao_gl = CompTextureWidget(comp, "mix", self.output_window.aspect)
        self._telao_gl = telao_gl
        self.output_window.aspect._gl_child = telao_gl
        self.output_window.aspect.gl_mode = True
        telao_gl.show()
        # stills dos decks viram textura do compositor (lado A=PGM,
        # B=PVW). O telão não tem still próprio: mostra a mistura.
        self.pgm_aspect.on_still_changed = (
            lambda pix: self._comp_on_still("a", pix))
        self.pvw_aspect.on_still_changed = (
            lambda pix: self._comp_on_still("b", pix))
        comp.progress.connect(self._comp_on_progress)
        comp.finished.connect(self._comp_on_finished)
        comp.failed.connect(self._comp_fallback)
        comp.attach_decks(self.pgm, self.pvw)
        self._comp_active = True
        self._black_watchdog = BlackWatchdog()
        self._black_probe_last = 0.0
        self._comp_hwdec_last = 0.0
        for aspect in (self.pgm_aspect, self.pvw_aspect,
                       self.output_window.aspect):
            try:
                aspect._layout_child(defer_video=False)
            except Exception:
                pass
        # Watchdog: se o GL não inicializar (driver/contexto), volta
        # ao caminho clássico sozinho, sem travar a abertura.
        QTimer.singleShot(3000, self._comp_watchdog)
        print("[compositor] widgets GL criados; aguardando contexto")
        self._update_engine_status()

    def _comp_watchdog(self):
        comp = getattr(self, "_comp_widget", None)
        if not self._comp_active or comp is None:
            return
        if not comp._gl_ready and not comp._failed:
            self._comp_fallback("contexto OpenGL não inicializou")

    def _comp_on_still(self, side, pixmap):
        comp = getattr(self, "_comp_widget", None)
        if comp is None or not self._comp_active:
            return
        try:
            if pixmap is None or pixmap.isNull():
                comp.clear_still(side)
            else:
                # stretch só quando o formato do deck pede deformar;
                # o pixmap já vem formatado p/ 16:9/4:3 nesses modos.
                comp.set_still(side, pixmap.toImage())
        except Exception as e:
            print("[compositor] still:", e)

    def _comp_fallback(self, reason=""):
        """Fallback total: volta ao comportamento da v2.1.0.

        Esconde os widgets GL, recria PGM/PVW como decks wid e
        recarrega a mídia atual nos tempos atuais. Idempotente.
        """
        if not getattr(self, "_comp_active", False) and \
                getattr(self, "_comp_widget", None) is None:
            return
        print(f"[compositor] FALLBACK p/ caminho clássico: {reason}")
        self._comp_fallback_reason = str(reason or "desligado")
        self._comp_log(
            f"FALLBACK p/ clássico: {self._comp_fallback_reason} "
            f"(MPV_OK={MPV_OK} erro={globals().get('MPV_ERROR', '')} "
            f"COMP_GL_OK={COMP_GL_OK} "
            f"gl={getattr(getattr(self, '_comp_widget', None), '_gl_info', '')})")
        self._comp_active = False
        self._comp_enabled = False
        self._comp_transition = False
        self._comp_gl_logged = False
        comp = getattr(self, "_comp_widget", None)
        # estado atual p/ recarregar igual
        pgm_path, pgm_kind = self.pgm_path, self.pgm_kind
        pvw_path = self.pvw_path
        pgm_ms = 0
        try:
            if self.pgm is not None:
                pgm_ms = int(self.pgm.time() or 0)
        except Exception:
            pass
        try:
            if comp is not None:
                comp.cancel_transition()
                comp.shutdown()
                comp.hide()
        except Exception:
            pass
        for gl in (getattr(self, "_pvw_gl", None),
                   getattr(self, "_telao_gl", None)):
            try:
                if gl is not None:
                    gl.shutdown()
                    gl.hide()
            except Exception:
                pass
        self._comp_widget = None
        self._pvw_gl = None
        self._telao_gl = None
        for aspect in (self.pgm_aspect, self.pvw_aspect,
                       self.output_window.aspect):
            try:
                aspect._gl_child = None
                aspect.gl_mode = False
                aspect.on_still_changed = None
            except Exception:
                pass
        # recria decks wid
        for attr, surf, name, muted in (
                ("pvw", self.pvw_surface, "PVW", True),
                ("pgm", self.pgm_surface, "PGM", False)):
            try:
                old = getattr(self, attr)
                if old is not None:
                    old.release()
            except Exception:
                pass
            try:
                setattr(self, attr,
                        MPVDeck(surf, name, muted=muted, no_audio=False))
            except Exception as e:
                print(f"[compositor fallback deck {attr}]", e)
                setattr(self, attr, None)
        try:
            if self.pvw is not None:
                self.pvw_aspect._on_resized = self.pvw._bind
            if self.pgm is not None:
                self.pgm_aspect._on_resized = self.pgm._bind
        except Exception:
            pass
        # recarrega o que estava no ar / no preview
        try:
            if pvw_path:
                self.load_pvw(pvw_path)
            else:
                self.pvw_aspect.force_blank()
        except Exception as e:
            print("[compositor fallback pvw]", e)
        try:
            if pgm_path and pgm_kind not in (None,):
                self._do_cut_impl(pgm_path)
                if pgm_kind == "video" and pgm_ms > 0 and self.pgm is not None:
                    QTimer.singleShot(
                        250, lambda ms=pgm_ms: self.pgm and self.pgm.set_time(ms))
            else:
                self.pgm_aspect.force_blank()
        except Exception as e:
            print("[compositor fallback pgm]", e)
        try:
            self.statusBar().showMessage(
                "⚠ Compositor desligado (fallback) — modo clássico "
                f"ativo: {self._comp_fallback_reason}", 12000)
        except Exception:
            pass
        self._update_engine_status()

    def _comp_eligible(self, target_kind):
        """A transição pode ir pelo compositor?"""
        if not getattr(self, "_comp_active", False):
            return False
        comp = getattr(self, "_comp_widget", None)
        if comp is None or comp._failed or not comp._gl_ready:
            # GL ainda não ligou (watchdog 3 s): TAKE agora cairia
            # num compositor sem quadro = demora/desbotamento.
            return False
        ok = (None, "video", "image", "pdf", "slide")
        return self.pgm_kind in ok and target_kind in ok

    def _comp_covers_pgm(self):
        """O telão já mostra a mistura? (PGM é mídia do compositor)"""
        return bool(getattr(self, "_comp_active", False)) and \
            self.pgm_kind in (None, "video", "image", "pdf", "slide")

    def _comp_telao_gl_visible(self, visible):
        """Câmera/cronômetro no PGM: telão volta p/ o deck clássico."""
        for gl in (getattr(self, "_telao_gl", None),):
            try:
                if gl is not None:
                    gl.setVisible(bool(visible))
            except Exception:
                pass
        try:
            self.output_window.aspect.gl_mode = bool(visible)
            if not visible:
                # mostra o que o deck do telão tem (vídeo ou still)
                if self.output_window.aspect._mode == "still":
                    self.output_window.aspect.still.show()
                else:
                    self.output_window.aspect.video.show()
            else:
                self.output_window.aspect.video.hide()
                self.output_window.aspect.still.hide()
                self.output_window.aspect._layout_child(defer_video=False)
        except Exception:
            pass

    def _comp_start_transition(self, path, mode, duration_ms, manual=False):
        """TAKE/fader pelo compositor: t anima, decks trocam de papel."""
        comp = self._comp_widget
        self._comp_transition = True
        self._fader_pending_mode = str(mode or "FADE").upper()
        # duração efetiva nunca 0 (barra em zero = sintoma do Alan)
        duration_ms = sanitize_fade_ms(duration_ms) \
            if self._fader_pending_mode in ("FADE", "DIP") \
            else int(duration_ms or FADE_DEFAULT_MS)
        self._fader_pending_ms = int(duration_ms)
        try:
            seek_age = None
            last_seek = float(getattr(self.pvw, "_last_seek_mono", 0) or 0)
            if last_seek:
                seek_age = int((time.monotonic() - last_seek) * 1000)
            comp.set_diag_context({
                "configured_ms": int(self.ppt_speed.value()),
                "displayed_ms": int(self.ppt_speed.value()),
                "pvw_seek_age_ms": seek_age,
            })
        except Exception:
            pass
        self._fader_was_manual = bool(manual)
        self.transition_target_path = path
        # áudio: PVW entra do IN tocando em volume 0 (crossfade)
        self._vlc_begin_op()
        self.transition_running = True
        self._transition_started_ts = time.time()
        self._transition_prev_pgm = self.pgm_path
        self.transition_phase = "compositor"
        self._fader_audio_begin(path)
        if manual:
            comp.start_manual(self._fader_pending_mode, duration_ms)
        else:
            comp.start_auto(self._fader_pending_mode, duration_ms)
        # Cosmético (label/alavanca) depois dos primeiros quadros:
        # nada de GUI entre o clique e o fade andar.
        _label = f"→ {self._fader_pending_mode} • {int(duration_ms)} ms"
        QTimer.singleShot(50, lambda: self.trans_state.setText(_label))
        if not manual:
            QTimer.singleShot(50, lambda: self._fader_set_ui(0.0))
        print(f"[compositor] transição {self._fader_pending_mode} "
              f"{duration_ms}ms manual={manual}")

    def _comp_on_progress(self, t):
        if not self._comp_transition:
            return
        try:
            self._fader_audio_set(float(t))
        except Exception:
            pass
        try:
            self._fader_on_progress(float(t))
        except Exception:
            pass

    def _comp_on_finished(self, completed):
        if not self._comp_transition:
            return
        self._comp_transition = False
        self.transition_running = False
        self._fader_manual_dragging = False
        self._fader_set_ui(0.0)
        self._vlc_end_op(100 if completed else 0)
        self.trans_state.setText("")
        self.set_live_status("LIVE")
        if completed:
            self._comp_finalize_swap()
        else:
            # voltou: áudio do monitor volta (PVW vivo segue tocando)
            self._fader_audio_cancel()
        try:
            comp = getattr(self, "_comp_widget", None)
            diag = comp.last_transition_diag if comp is not None else None
            if diag:
                self._transition_log(
                    f"compositor {diag.get('mode')} "
                    f"configurado={diag.get('configured_ms')}ms "
                    f"efetivo={diag.get('duration_ms')}ms"
                    f"{' manual' if diag.get('manual') else ''} "
                    f"{'completou' if diag.get('completed') else 'voltou'} · "
                    f"clique→1ºquadro={diag.get('first_presented_ms')}ms · "
                    f"total={diag.get('wall_ms')}ms · "
                    f"PVWquente={diag.get('pvw_warm')} "
                    f"(renderHá={diag.get('pvw_render_age_ms')}ms "
                    f"seekHá={diag.get('pvw_seek_age_ms')}ms) · "
                    + format_first_frames(diag) + " · "
                    + format_interval_summary(diag)
                    + f" · render {float(diag.get('render_ms') or 0):.1f}ms"
                    f" · perdidos {diag.get('missed', 0)}"
                    f" · hwdec PGM={self._comp_hwdec_state.get('PGM', {}).get('current')}"
                    f" PVW={self._comp_hwdec_state.get('PVW', {}).get('current')}")
        except Exception as e:
            print("[transicoes.log]", e)
        self.transition_target_path = None

    def _comp_finalize_swap(self):
        """Troca de papéis estilo vMix/OBS, sem reload nem seek."""
        comp = self._comp_widget
        prev_path, prev_kind = self.pgm_path, self.pgm_kind
        new_path, new_kind = self.pvw_path, self.pvw_kind
        # decks e lados do compositor trocam juntos
        self.pgm, self.pvw = self.pvw, self.pgm
        try:
            self.pgm.name = "PGM"
            self.pvw.name = "PVW"
        except Exception:
            pass
        if comp is not None:
            comp.swap_sides()
        self.pgm_path, self.pgm_kind = new_path, new_kind
        self.pvw_path, self.pvw_kind = prev_path, prev_kind
        # labels/estado
        try:
            self.pgm_file.setText(Path(new_path).name if new_path else "—")
            self.pvw_file.setText(Path(prev_path).name if prev_path else "—")
            self.pgm_state.setText("▶ NO AR" if new_kind == "video" else "● NO AR")
            self.pvw_state.setText("⏸ PREVIEW" if prev_kind == "video" else "● PREVIEW")
        except Exception:
            pass
        try:
            if new_path:
                self._update_marks_labels(new_path)
            self.update_deck_borders()
        except Exception:
            pass
        # áudio: novo PGM no volume do operador, desmutado (como o
        # CUT clássico); novo PVW pausa e volta p/ o IN dele.
        try:
            self._fader_audio_state = None
            if self.pgm is not None:
                self.pgm_mute_btn.setChecked(False)
                self.pgm.set_muted(False)
                self.pgm.set_volume(int(self.pgm_vol.value()))
                try:
                    self.pgm.set_rate(float(getattr(self, "current_rate", 1.0) or 1.0))
                except Exception:
                    pass
                if new_kind == "video" and self.pgm.ended():
                    # vídeo curto acabou durante o fade: volta ao IN
                    in_ms = self._get_marks(new_path).get("in") or 0
                    self.pgm.set_time(int(in_ms))
                    self.pgm.play()
                elif new_kind == "video" and not self.pgm.is_playing():
                    self.pgm.play()
        except Exception as e:
            print("[compositor swap áudio pgm]", e)
        try:
            if self.pvw is not None and prev_kind == "video":
                in_ms = self._get_marks(prev_path).get("in") or 0
                self.pvw.set_time(int(in_ms), exact=False)
                if self._pvw_should_live():
                    # segue vivo no Preview, pronto p/ voltar sem engasgo
                    self.pvw.play()
                    self.pvw_state.setText(
                        "▶ PREVIEW VIVO" if prev_path else "● PREVIEW")
                else:
                    self.pvw.pause()
                    self.pvw.show_first_frame(int(in_ms))
            self._apply_pvw_monitor_audio()
        except Exception as e:
            print("[compositor swap pvw]", e)
        try:
            self.mark_dirty()
        except Exception:
            pass
        print(f"[compositor] troca de papéis: PGM={Path(new_path).name if new_path else '—'} "
              f"PVW={Path(prev_path).name if prev_path else '—'}")

    def _comp_cut_swap(self, path):
        """CUT p/ o que já está no PVW: troca instantânea de papéis."""
        self._comp_transition = True
        self._fader_pending_mode = "CUT"
        self.transition_target_path = path
        # PVW vivo entra da posição atual (vMix); pausado entra do IN
        try:
            if self.pvw_kind == "video" and self.pvw is not None:
                if not (self._pvw_should_live() and self.pvw.is_playing()):
                    in_ms = self._get_marks(path).get("in") or 0
                    self.pvw.set_time(int(in_ms))
                    self.pvw.play()
        except Exception:
            pass
        self._comp_transition = False
        self._comp_finalize_swap()
        self.transition_target_path = None

    def _black_watchdog_tick(self, comp):
        """Cai p/ o clássico se a composta ficar preta com imagem
        nos lados (v3.2.4) ou preto total nos dois decks tocando
        (v3.2.3). Nunca sem imagem no ar."""
        if not comp._gl_ready or comp._failed:
            return
        now = time.time()
        if now - float(getattr(self, "_black_probe_last", 0.0)) < 0.5:
            return
        self._black_probe_last = now
        wd = getattr(self, "_black_watchdog", None)
        if wd is None:
            wd = self._black_watchdog = BlackWatchdog()
        def _playing(deck, kind):
            try:
                return (kind == "video" and deck is not None
                        and deck.player is not None
                        and bool(deck.media_path)
                        and deck.is_playing())
            except Exception:
                return False
        playing_a = _playing(self.pgm, self.pgm_kind)
        playing_b = _playing(self.pvw, self.pvw_kind)
        blocked = bool(self._comp_transition
                       or float(getattr(comp, "black", 0.0) or 0.0) > 0.01
                       or comp.has_still("a") or comp.has_still("b"))
        # v3.2.4: basta UM deck tocando (caso do Alan: PGM
        # tocando com imagem, PVW pausado, composta preta). A
        # lógica de falso positivo mora no BlackWatchdog.
        if not (playing_a or playing_b) or blocked:
            wd.feed(now * 1000.0, None, None, None,
                    playing_a, playing_b, blocked=True)
            return
        lum = comp.probe_luminance()
        if wd.feed(now * 1000.0, lum.get("a"), lum.get("b"),
                   lum.get("mix"), playing_a, playing_b):
            def _pct(v):
                return "?" if v is None else f"{v * 100:.1f}%"
            reason = ("imagem preta no compositor (luminância "
                      f"PGM {_pct(lum.get('a'))} · PVW "
                      f"{_pct(lum.get('b'))} · composta "
                      f"{_pct(lum.get('mix'))} com vídeos tocando)")
            self._comp_log("watchdog anti-preto disparou: " + reason
                           + f" · erros GL: {comp.gl_errors[-6:]}"
                           + f" · FBOs: {comp.fbo_status}"
                           + f" · proc NULL: {comp.proc_missing[:12]}")
            self._comp_fallback(reason)

    def _comp_tick_housekeeping(self):
        """Chamado do update_status: pacing contínuo, hwdec e stats."""
        comp = getattr(self, "_comp_widget", None)
        if comp is None or not self._comp_active:
            return
        if self._comp_transition:
            # Durante o fade: só pacing. Leitura de hwdec (propriedade
            # síncrona do mpv), stats e loop do PVW ficam p/ depois —
            # nada pesado entre os quadros da transição.
            try:
                comp.set_continuous(True)
            except Exception:
                pass
            return
        try:
            comp.sync_media_keys()
        except Exception:
            pass
        if comp._gl_ready and not getattr(self, "_comp_gl_logged", False):
            self._comp_gl_logged = True
            self._comp_log(f"compositor ATIVO · {comp._gl_info} · "
                           f"canvas {comp._canvas[0]}x{comp._canvas[1]}")
            self._update_engine_status()
        try:
            playing = False
            for deck in (self.pgm, self.pvw):
                if deck is not None and deck.player is not None \
                        and deck.is_playing():
                    playing = True
                    break
            comp.set_continuous(playing or self._comp_transition)
        except Exception:
            pass
        # PVW vivo: loop IN→OUT / religa no fim
        try:
            self._pvw_live_tick()
        except Exception:
            pass
        # Rede anti-preto (v3.2.4): sonda a cada ~500 ms com
        # qualquer deck tocando, fora de transição/FTB/still.
        try:
            self._black_watchdog_tick(comp)
        except Exception as e:
            print("[compositor] watchdog preto:", e)
        # hwdec-current por deck: propriedade SÍNCRONA do mpv —
        # a cada 2 s basta p/ diagnóstico (era a cada 80 ms, no
        # caminho dos quadros; suspeito do pico de 238 ms).
        _now_hw = time.time()
        if _now_hw - float(getattr(self, "_comp_hwdec_last", 0.0)) < 2.0:
            return
        self._comp_hwdec_last = _now_hw
        for deck in (self.pgm, self.pvw):
            try:
                if deck is None or deck.player is None:
                    continue
                if deck.media_path:
                    hw = deck.player.hwdec_current
                    interop = None
                    try:
                        interop = deck.player.hwdec_interop
                    except Exception:
                        pass
                    self._comp_hwdec_state[deck.name] = {
                        "current": hw, "interop": interop}
                    if id(deck) not in self._comp_hwdec_logged:
                        print(f"[compositor] {deck.name} hwdec-current={hw} "
                              f"interop={interop}")
                        self._comp_hwdec_logged.add(id(deck))
            except Exception:
                pass
        # stats a cada ~5s, só log (estilo Render Time do vMix)
        now = time.time()
        if now - float(self._comp_stats_last or 0.0) >= 5.0:
            self._comp_stats_last = now
            try:
                st = comp.stats
                if int(st.get("presented") or 0) > 0:
                    print(f"[compositor] render {float(st['render_ms']):.1f}ms/frame "
                          f"· apresentados {st['presented']} "
                          f"· swaps perdidos {st['missed']} "
                          f"· canvas {st['canvas'][0]}x{st['canvas'][1]}")
            except Exception:
                pass


    def _fader_engine(self):
        eng = getattr(self, "_gpu_fader", None)
        if eng is None:
            eng = GpuFaderEngine(self)
            eng.progress_changed.connect(self._fader_on_progress)
            eng.finished.connect(self._fader_on_finished)
            eng.failed.connect(self._fader_on_failed)
            self._gpu_fader = eng
        return eng

    def _fader_surface_rects(self):
        """Retângulos globais do quadro PGM (e TELÃO) p/ os overlays."""
        rects = []
        try:
            x, y, cw, ch = self.pgm_aspect._frame_geom()
            p = self.pgm_aspect.mapToGlobal(QPoint(x, y))
            rects.append(("pgm", QRect(p.x(), p.y(), cw, ch), cw / max(1, ch)))
        except Exception as e:
            print("[fader] rect PGM:", e)
        if self._telao_is_open():
            try:
                asp = self.output_window.aspect
                x, y, cw, ch = asp._frame_geom()
                p = asp.mapToGlobal(QPoint(x, y))
                rects.append(("telao", QRect(p.x(), p.y(), cw, ch), cw / max(1, ch)))
            except Exception as e:
                print("[fader] rect TELÃO:", e)
        return rects

    def _fader_max_decode_w(self):
        """Teto de decodificação do fader conforme a superfície.

        Decodificar/upload 1920 p/ um monitor PGM de ~900 px só
        queima CPU e gera judder; com telão 1080p aberto, usa 1920.
        Mínimo 1280 p/ não perder qualidade se a janela crescer.
        """
        try:
            widths = [r.width() for _k, r, _a in self._fader_surface_rects()]
            if widths:
                return int(max(1280, min(FADER_MAX_W, max(widths) * 1.25)))
        except Exception:
            pass
        return FADER_MAX_W

    def _fader_still_image(self, path):
        """Still exatamente como exibido (formato SRC/WS/4:3 aplicado)."""
        pix = self._still_pixmap_for(path, max_w=1920)
        if pix is None or pix.isNull():
            return None
        fmt = "source"
        try:
            fmt = str(self._media_format_of(path) or "source").lower()
            pix = self._format_pixmap_for_mode(pix, fmt)
        except Exception as e:
            print("[pvw format]", e)
        img = pix.toImage().convertToFormat(QImage.Format_RGBA8888)
        return img, img.width() / max(1, img.height()), fmt == "stretch"

    def _fader_video_aspect(self, path):
        """(aspecto de exibição ou None=nativo, stretch) do formato."""
        try:
            fmt = str(self._media_format_of(path) or "source").lower()
        except Exception:
            fmt = "source"
        if fmt in ("widescreen", "anamorphic"):
            return 16.0 / 9.0, False
        if fmt == "normal":
            return 4.0 / 3.0, False
        if fmt == "stretch":
            return None, True
        return None, False

    def _fader_screenshot(self, deck):
        """Quadro atual do MPV (screenshot-raw) p/ início sem pulo."""
        try:
            player = getattr(deck, "player", None)
            if player is None:
                return None
            res = player.command("screenshot-raw")
            if not isinstance(res, dict):
                return None
            w = int(res.get("w") or 0)
            h = int(res.get("h") or 0)
            stride = int(res.get("stride") or 0)
            fmt = str(res.get("format") or "")
            data = res.get("data")
            if w < 2 or h < 2 or stride < w or not data:
                return None
            data = bytes(data)
            if fmt in ("bgr0", "bgra"):
                img = QImage(data, w, h, stride, QImage.Format_RGB32).copy()
                return img.rgbSwapped().convertToFormat(QImage.Format_RGBA8888)
            if fmt in ("rgb0", "rgba"):
                img = QImage(data, w, h, stride, QImage.Format_RGBX8888).copy()
                return img.convertToFormat(QImage.Format_RGBA8888)
            print("[fader] screenshot-raw formato desconhecido:", fmt)
            return None
        except Exception as e:
            print("[fader] screenshot-raw:", e)
            return None

    def _fader_screenshot_out(self):
        return self._fader_screenshot(getattr(self, "pgm", None))

    def _fader_screenshot_in(self):
        return self._fader_screenshot(getattr(self, "pvw", None))

    def _fader_marks_in_ms(self, path):
        try:
            return int(self._get_marks(path).get("in") or 0)
        except Exception:
            return 0

    def _fader_pgm_time_ms(self):
        try:
            return int(self.pgm.time() or 0)
        except Exception:
            return 0

    # ---- áudio do fader: crossfade real via PVW quando possível ----
    def _fader_audio_begin(self, target):
        state = {
            "cfg": float(self._configured_transition_volume()),
            "cross": False,
            "target": target,
        }
        try:
            if (
                media_kind(target) == "video"
                and getattr(self, "pvw", None) is not None
                and str(getattr(self, "pvw_path", "") or "") == str(target)
            ):
                # PVW vivo já tocando: NÃO seeka (seek = engasgo nos
                # primeiros quadros); só desmuta subindo o volume.
                # Pausado no IN (clássico/pausa manual): seek+play.
                live = bool(self._pvw_should_live()
                            and self.pvw.is_playing())
                state["live"] = live
                if not live:
                    self.pvw.set_time(self._fader_marks_in_ms(target),
                                      exact=False)
                # cadeia de áudio já quente em volume 0 (sem mute):
                # a rampa é só volume, sem reabrir saída no TAKE
                self.pvw.set_output_volume(0)
                if not live:
                    self.pvw.play()
                state["cross"] = True
        except Exception as e:
            print("[fader] audio begin:", e)
        self._fader_audio_state = state

    def _fader_audio_set(self, alpha):
        st = getattr(self, "_fader_audio_state", None)
        if not st:
            return
        g_out, g_in = fader_audio_gains(alpha)
        vol_out = int(round(st["cfg"] * g_out))
        vol_in = int(round(st["cfg"] * g_in))
        # Só manda p/ o MPV quando o inteiro muda (degrau audível é
        # o inteiro; repetir o mesmo valor a 125 Hz só gera churn).
        if st.get("last_out") != vol_out:
            st["last_out"] = vol_out
            try:
                if getattr(self, "pgm", None) is not None:
                    self.pgm.set_output_volume(vol_out)
            except Exception as e:
                print("[fader audio pgm]", e)
        if st.get("cross") and st.get("last_in") != vol_in:
            st["last_in"] = vol_in
            try:
                self.pvw.set_output_volume(vol_in)
            except Exception as e:
                print("[fader audio pvw]", e)

    def _fader_audio_commit(self):
        # _do_cut_impl já pôs o PGM no volume configurado. PVW volta ao
        # estado mute/PFL do operador (e será recarregado no finalize).
        try:
            self._apply_pvw_monitor_audio()
        except Exception as e:
            print("[pvw monitor audio]", e)
        self._fader_audio_state = None

    def _fader_audio_cancel(self):
        st = getattr(self, "_fader_audio_state", None) or {}
        try:
            if getattr(self, "pgm", None) is not None:
                cfg = st.get("cfg")
                if cfg is None:
                    cfg = float(self._configured_transition_volume())
                self.pgm.set_output_volume(int(round(cfg)))
        except Exception:
            pass
        if st.get("cross") and not st.get("live"):
            try:
                self.pvw.pause()
                self.pvw.set_time(self._fader_marks_in_ms(st.get("target")))
            except Exception as e:
                print("[pvw pause]", e)
        # PVW vivo: continua tocando; só o áudio do monitor volta
        try:
            self._apply_pvw_monitor_audio()
        except Exception as e:
            print("[pvw monitor audio]", e)
        self._fader_audio_state = None

    # ---- corte final por baixo do overlay + espera do quadro novo ----
    def _fader_commit(self, target, elapsed_ms):
        self._fader_seek_target_ms = None
        self._fader_commit_ts = time.time()
        self._fader_hold_samples = []
        # Silencia o áudio cross do PVW ANTES de o PGM assumir no
        # volume cheio: os dois tocando o mesmo conteúdo com atraso
        # de load vira eco/clique no corte final.
        st = getattr(self, "_fader_audio_state", None) or {}
        if st.get("cross"):
            try:
                self.pvw.set_output_volume(0)
                self.pvw.pause()
            except Exception as e:
                print("[fader commit pvw]", e)
        self._do_cut_impl(target)
        if media_kind(target) == "video":
            target_ms = int(self._fader_marks_in_ms(target) + max(0, int(elapsed_ms or 0)))
            self._fader_seek_target_ms = target_ms
            try:
                self.pgm.set_time(target_ms)
                self.pgm.play()
            except Exception as e:
                print("[fader] commit seek PGM:", e)
            try:
                if self._telao_is_open():
                    self.output.set_time(target_ms)
                    self.output.play()
            except Exception:
                pass

    def _fader_hold_done(self):
        """MPV já está no quadro que o overlay mostra?

        Exige: tempo mínimo desde o corte (load+paint), time-pos
        perto do alvo do overlay e avançando (não preso no seek).
        O overlay continua tocando o vídeo enquanto isso, então
        esperar um pouco mais não congela nada.
        """
        commit_ts = float(getattr(self, "_fader_commit_ts", 0) or 0)
        if time.time() - commit_ts < 0.12:
            return False
        target = getattr(self, "_fader_seek_target_ms", None)
        if target is None:
            # still: corte síncrono; só espera o próximo paint
            return True
        try:
            pos = int(self.pgm.time() or 0)
        except Exception:
            return False
        # alvo do overlay avança junto com o relógio da transição
        overlay_target = target + int((time.time() - commit_ts) * 1000)
        samples = getattr(self, "_fader_hold_samples", None)
        if samples is None:
            samples = self._fader_hold_samples = []
        samples.append(pos)
        del samples[:-3]
        advancing = len(samples) >= 2 and samples[-1] > samples[0]
        return advancing and pos >= overlay_target - 120

    def _fader_set_ui(self, alpha):
        try:
            self.fader_slider.blockSignals(True)
            self.fader_slider.setValue(int(round(max(0.0, min(1.0, alpha)) * 1000)))
            self.fader_slider.blockSignals(False)
            self.fader_pct.setText(f"{int(round(max(0.0, min(1.0, alpha)) * 100))}%")
        except Exception:
            pass

    def _fader_on_progress(self, alpha):
        if getattr(self, "_fader_manual_dragging", False):
            return
        # UI a ~30 Hz basta p/ a alavanca; 125 Hz só rouba CPU do tick
        last = float(getattr(self, "_fader_ui_alpha", -1.0))
        if abs(alpha - last) >= 0.01 or alpha in (0.0, 1.0):
            self._fader_ui_alpha = alpha
            self._fader_set_ui(alpha)

    def _fader_on_failed(self):
        """Motor novo nem mostrou overlay: caminho antigo, sem buraco."""
        if getattr(self, "transition_phase", "") != "gpu_fader":
            return
        self.transition_running = False
        self._fader_manual_dragging = False
        self._fader_set_ui(0.0)
        if getattr(self, "_fader_was_manual", False):
            # operador só arrastou o fader: não completar sozinho
            print("[fader] manual falhou; sem fallback automático")
            self.trans_state.setText("Fader: não foi possível misturar")
            self._vlc_end_op(0)
            return
        print("[fader] fallback p/ transição antiga")
        self._start_transition_legacy(
            self.transition_target_path,
            getattr(self, "_fader_pending_mode", "FADE"),
            getattr(self, "_fader_pending_ms", 500),
        )

    def _fader_on_finished(self, completed):
        if getattr(self, "transition_phase", "") != "gpu_fader":
            return
        try:
            total = int((time.time() - float(
                getattr(self, "_transition_started_ts", 0) or time.time())) * 1000)
            self._transition_log(
                f"CLÁSSICO gpu_fader fim completou={bool(completed)} "
                f"total={total}ms efetivo={getattr(self, '_fader_pending_ms', '?')}ms")
        except Exception:
            pass
        path = self.transition_target_path
        prev = getattr(self, "_transition_prev_pgm", None)
        self.transition_running = False
        self._fader_manual_dragging = False
        self._fader_set_ui(0.0)
        self._vlc_end_op(100 if completed else 0)
        self.trans_state.setText("")
        self.set_live_status("LIVE")
        try:
            self.output_state.setText(
                "TELÃO: ONLINE" if self._telao_is_open() else "TELÃO: fechado"
            )
        except Exception:
            pass
        self.update_deck_borders()
        if completed:
            try:
                QTimer.singleShot(120, self.apply_telao_aspect)
            except Exception:
                pass
            if prev and path and str(prev) != str(path) and not getattr(self, "modo_ppt", False):
                QTimer.singleShot(180, lambda p=prev: self._restore_prev_pgm_to_pvw(p))

    # ---- fader manual (T-bar) ----
    def _fader_cancel_if_active(self):
        """Corte direto (Input→PGM, auto-next, abrir projeto) durante
        transição: cancela o fader antes, sem overlay/áudio presos."""
        eng = getattr(self, "_gpu_fader", None)
        if eng is not None and eng.active:
            self._cancel_visual_transition()
        if getattr(self, "_comp_transition", False):
            self._cancel_visual_transition()

    def _fader_slider_pressed(self):
        if getattr(self, "modo_ppt", False) or getattr(self, "ftb_running", False):
            return
        # Compositor permanente: a mão move o t direto no shader.
        if getattr(self, "_comp_active", False):
            comp = self._comp_widget
            if self._comp_transition:
                comp.grab_manual()  # mão manda sobre o TAKE automático
                self._fader_manual_dragging = True
                self._fader_was_manual = True
                return
            if self.transition_running:
                return
            prev = getattr(self, "pgm_path", None)
            target = getattr(self, "pvw_path", None)
            if not prev or not target:
                self.trans_state.setText("Fader: carregue PVW e PGM")
                QTimer.singleShot(60, lambda: self._fader_set_ui(0.0))
                return
            if not self._comp_eligible(media_kind(target)):
                self.trans_state.setText("Fader: só imagem/vídeo/PDF (câmera usa TAKE)")
                QTimer.singleShot(60, lambda: self._fader_set_ui(0.0))
                return
            mode = str(self.transition_combo.currentText() or "FADE").upper()
            if mode not in ("FADE", "DIP"):
                mode = "FADE"
            self._comp_start_transition(
                target, mode, self._vmix_fade_duration_ms(), manual=True)
            self._fader_manual_dragging = True
            comp.set_manual_t(self.fader_slider.value() / 1000.0)
            return
        eng = self._fader_engine()
        if eng.active:
            eng.grab_manual()  # mão manda sobre o TAKE automático
            self._fader_manual_dragging = True
            return
        if self.transition_running:
            return
        prev = getattr(self, "pgm_path", None)
        target = getattr(self, "pvw_path", None)
        if not prev or not target:
            self.trans_state.setText("Fader: carregue PVW e PGM")
            QTimer.singleShot(60, lambda: self._fader_set_ui(0.0))
            return
        mode = str(self.transition_combo.currentText() or "FADE").upper()
        if mode not in ("FADE", "DIP"):
            mode = "FADE"
        try:
            if not eng.prepare(prev, target, mode):
                self.trans_state.setText("Fader: só imagem/vídeo/PDF (câmera usa TAKE)")
                QTimer.singleShot(60, lambda: self._fader_set_ui(0.0))
                return
        except Exception as e:
            print("[fader] manual prepare:", e)
            QTimer.singleShot(60, lambda: self._fader_set_ui(0.0))
            return
        self._vlc_begin_op()
        self.transition_running = True
        self._transition_started_ts = time.time()
        self.transition_target_path = target
        self._transition_prev_pgm = prev
        self.transition_phase = "gpu_fader"
        self._fader_pending_mode = mode
        self._fader_pending_ms = self._vmix_fade_duration_ms()
        self._fader_was_manual = True
        self.trans_state.setText(f"→ FADER {mode}")
        eng.set_duration(self._fader_pending_ms)
        eng.start_manual()
        self._fader_manual_dragging = True
        eng.set_manual_p(self.fader_slider.value() / 1000.0)

    def _fader_slider_moved(self, value):
        try:
            self.fader_pct.setText(f"{int(round(value / 10.0))}%")
        except Exception:
            pass
        if getattr(self, "_fader_manual_dragging", False):
            if getattr(self, "_comp_transition", False):
                self._comp_widget.set_manual_t(value / 1000.0)
            else:
                self._fader_engine().set_manual_p(value / 1000.0)

    def _fader_slider_released(self):
        if getattr(self, "_fader_manual_dragging", False):
            self._fader_manual_dragging = False
            if getattr(self, "_comp_transition", False):
                # ≥0,5 completa, <0,5 volta (proporcional, sem corte)
                self._comp_widget.release_manual(
                    getattr(self, "_fader_pending_ms", 500))
            else:
                self._fader_engine().release_manual()

    def _start_transition(self, path, transition, duration_ms):
        """TAKE FADE/DIP: compositor permanente (v3.0.0) como caminho
        principal; sem ele, motor GPU do fader; falha → caminho antigo."""
        prev = getattr(self, "pgm_path", None)
        if not prev or not path:
            return self._do_cut(path)
        mode = str(transition or "FADE").upper()
        if mode in ("FADE", "DIP"):
            duration_ms = sanitize_fade_ms(duration_ms)
        if mode in ("FADE", "DIP") and self._comp_eligible(media_kind(path)):
            if self._comp_transition:
                self._comp_widget.finish_now()
                return
            self._comp_start_transition(path, mode, duration_ms)
            return
        if mode in ("FADE", "DIP"):
            try:
                eng = self._fader_engine()
                if eng.active:
                    eng.finish_now()
                    return
                if eng.prepare(prev, path, mode):
                    self._transition_log(
                        f"CLÁSSICO gpu_fader {mode} "
                        f"configurado={int(self.ppt_speed.value())}ms "
                        f"efetivo={int(duration_ms)}ms "
                        f"motivo_fallback={self._comp_fallback_reason or 'não elegível'}")
                    self._vlc_begin_op()
                    self.transition_running = True
                    self._transition_started_ts = time.time()
                    self.transition_target_path = path
                    self._transition_prev_pgm = prev
                    self.transition_start_vol = (
                        self.pgm.get_volume() if getattr(self, "pgm", None) else 100
                    )
                    self.transition_phase = "gpu_fader"
                    self._fader_pending_mode = mode
                    self._fader_pending_ms = duration_ms
                    self._fader_was_manual = False
                    self.trans_state.setText(f"→ {mode} • {int(duration_ms)} ms")
                    eng.start_auto(duration_ms)
                    return
            except Exception as e:
                print("[fader] start:", e)
        return self._start_transition_legacy(path, transition, duration_ms)

    def _start_transition_legacy(self, path, transition, duration_ms):
        """Caminho antigo (fallback): crossfade OpenCV vídeo→vídeo ou
        cortina preta SafeFade para o resto (câmera/stream/etc.)."""
        prev = getattr(self, "pgm_path", None)
        if not prev or not path:
            return self._do_cut(path)
        duration_ms = sanitize_fade_ms(duration_ms)
        self._transition_log(
            f"CLÁSSICO legacy {str(transition).upper()} "
            f"configurado={int(self.ppt_speed.value())}ms "
            f"efetivo={int(duration_ms)}ms "
            f"motivo_fallback={self._comp_fallback_reason or 'não elegível'}")
        try:
            self._vlc_begin_op()
            self.transition_running = True
            self._transition_started_ts = time.time()
            self.transition_target_path = path
            self._transition_prev_pgm = prev
            self.transition_start_vol = self.pgm.get_volume()
            self.transition_phase = "video_crossfade"
            self.trans_state.setText(f"→ {str(transition).upper()} • {int(duration_ms)} ms")

            # Crossfade de imagem real somente em arquivos de vídeo comuns.
            crossfade_ok = False
            if (str(transition).upper() in ("FADE", "DIP") and CV2_OK
                    and media_kind(prev) == "video" and media_kind(path) == "video"):
                if not hasattr(self, "_crossfade_engine"):
                    self._crossfade_engine = FrameCrossfadeEngine(self)
                crossfade_ok = self._crossfade_engine.start(prev, path, transition, duration_ms)
            if crossfade_ok:
                self._transition_audio_start = self._configured_transition_volume()
                try:
                    self.pgm.set_volume(self._transition_audio_start)
                except Exception:
                    pass
                self.transition_phase = "video_crossfade"
                self.transition_timer.start(16)
                return

            self.transition_phase = "safe_fade"
            if not hasattr(self, "_safe_fade"):
                self._safe_fade = SafeFadeController(self)
            ok = self._safe_fade.start(path, duration_ms, transition=transition)
            if not ok:
                self.transition_running = False
                self._vlc_end_op(0)
                return self._do_cut(path)
            self.transition_timer.start(16)
        except Exception as e:
            print("[transition start]", e)
            try:
                if hasattr(self, "_crossfade_engine"):
                    self._crossfade_engine.stop()
            except Exception:
                pass
            self.transition_running = False
            self._vlc_end_op(0)
            self._do_cut(path)

    def _configured_transition_volume(self):
        try:
            return max(0, min(100, int(self.pgm_vol.value())))
        except Exception:
            try:
                return max(0, min(100, int(self.pgm.get_volume())))
            except Exception:
                return 100

    def _transition_step(self):
        if not self.transition_running:
            self.transition_timer.stop()
            return
        if getattr(self, "transition_phase", "") == "gpu_fader":
            return  # GpuFaderEngine tem timer próprio e finaliza via sinal
        try:
            # Crossfade de vídeo: exibe a mescla dos dois vídeos de verdade.
            if getattr(self, "transition_phase", "") == "video_crossfade":
                engine = getattr(self, "_crossfade_engine", None)
                if engine is not None and not engine.step():
                    return
                path = self.transition_target_path
                # O vídeo novo assume o motor MPV por baixo da camada composta.
                try:
                    self._do_cut_impl(path)
                    # Mantém a continuidade temporal: o MPV assume o clipe no
                    # ponto em que a camada de crossfade terminou, respeitando IN.
                    if engine is not None and media_kind(path) == "video":
                        _elapsed = min(
                            engine.duration_ms,
                            max(0.0, (time.perf_counter() - engine.t0) * 1000.0),
                        )
                        target_ms = int(engine.target_start_ms + _elapsed)
                        try:
                            self.pgm.set_time(target_ms)
                            self.pgm.play()
                        except Exception:
                            pass
                        try:
                            if self._telao_is_open():
                                self.output.set_time(target_ms)
                                self.output.play()
                        except Exception:
                            pass
                finally:
                    if engine is not None:
                        engine.stop()
            elif hasattr(self, "_safe_fade") and self._safe_fade.running:
                return

            self.transition_timer.stop()
            path = self.transition_target_path
            self.transition_running = False
            try:
                total = int((time.time() - float(
                    getattr(self, "_transition_started_ts", 0) or time.time())) * 1000)
                self._transition_log(
                    f"CLÁSSICO legacy fim fase={self.transition_phase} "
                    f"total={total}ms")
            except Exception:
                pass
            self._vlc_end_op(100)
            self.trans_state.setText("")
            self.set_live_status("LIVE")
            try:
                self.output_state.setText("TELÃO: ONLINE" if self._telao_is_open() else "TELÃO: fechado")
            except Exception:
                pass
            self.update_deck_borders()
            try:
                QTimer.singleShot(120, self.apply_telao_aspect)
            except Exception:
                pass
            prev = getattr(self, "_transition_prev_pgm", None)
            if prev and path and str(prev) != str(path) and not getattr(self, "modo_ppt", False):
                QTimer.singleShot(180, lambda p=prev: self._restore_prev_pgm_to_pvw(p))
        except Exception as e:
            print("[transition step]", e)
            self.transition_running = False
            try:
                self.transition_timer.stop()
            except Exception:
                pass
            try:
                if hasattr(self, "_crossfade_engine"):
                    self._crossfade_engine.stop()
            except Exception:
                pass
            try:
                if hasattr(self, "_safe_fade"):
                    self._safe_fade.stop()
            except Exception:
                pass
            try:
                self._vlc_end_op(0)
            except Exception:
                pass

    def _cancel_visual_transition(self):
        """Cancela qualquer transição sem vazar overlay/thread/volume."""
        if getattr(self, "_comp_transition", False):
            try:
                # volta p/ t=0; _comp_on_finished restaura áudio/PVW
                self._comp_widget.cancel_transition()
            except Exception as e:
                print("[compositor] cancel:", e)
        eng = getattr(self, "_gpu_fader", None)
        if eng is not None and eng.active:
            try:
                eng.cancel()  # restaura áudio/PVW e emite finished
            except Exception as e:
                print("[fader] cancel:", e)
        try:
            if hasattr(self, "_safe_fade"):
                self._safe_fade.stop()
        except Exception as e:
            print("[cancel safe_fade]", e)
        try:
            if hasattr(self, "_crossfade_engine"):
                self._crossfade_engine.stop()
        except Exception as e:
            print("[cancel crossfade]", e)
        try:
            self.transition_timer.stop()
        except Exception:
            pass
        self.transition_running = False
        self._fader_manual_dragging = False
        try:
            self._fader_set_ui(0.0)
        except Exception:
            pass
        try:
            self._vlc_end_op(0)
        except Exception:
            pass

    def play_pvw(self):
        self._pvw_operator_paused = False
        self.pvw.play()

    def restart_pvw(self):
        if self.pvw_kind != "video" or not self.pvw_path:
            return
        marks = self._get_marks(self.pvw_path)
        t = marks.get("in") if marks.get("in") is not None else 0
        self._pvw_operator_paused = False
        self.pvw.set_time(int(t or 0))
        self.pvw.play()

    def restart_pgm(self):
        if self.pgm_kind != "video" or not self.pgm_path:
            return
        marks = self._get_marks(self.pgm_path)
        t = marks.get("in") if marks.get("in") is not None else 0
        self.pgm.set_time(int(t or 0))
        self.output.set_time(int(t or 0))
        self.pgm.play()
        self.output.play()
        self.set_live_status("LIVE")

    def pause_pvw(self):
        # pausa manual manda: PVW vivo não religa sozinho
        self._pvw_operator_paused = True
        self.pvw.pause()

    def stop_pvw(self):
        self.pvw.stop()

    def set_pvw_volume(self, v):
        """Volume só do PVW. Com PFL respeita monitor; sem PFL só se não estiver mudo."""
        try:
            self._apply_pvw_monitor_audio()
        except Exception as e:
            print("[pvw vol]", e)
            try:
                if not self.pvw_mute_btn.isChecked():
                    self.pvw.set_volume(int(v))
            except Exception:
                pass


    def toggle_pgm_play_pause(self):
        """Tecla Espaço: alterna play/pause no PGM (+ TELÃO se aberto)."""
        if self.transition_running or self.ftb_running:
            return
        # PPT isolado: espaço não interfere na sequência de slides
        if getattr(self, "modo_ppt", False):
            return
        try:
            playing = bool(self.pgm.is_playing()) and self.pgm_kind == "video"
        except Exception:
            playing = False
        if playing:
            self.pause_pgm()
        else:
            # só play se houver mídia de vídeo no PGM
            if getattr(self, "pgm_kind", None) == "video" and getattr(self, "pgm_path", None):
                self.play_pgm()
            elif getattr(self, "pgm_path", None):
                # foto/pdf no ar: espaço não faz nada agressivo
                pass
            else:
                self.play_pgm()

    def play_pgm(self):
        """Play PGM + TELÃO em lockstep (motor PgmTelaoMotor)."""
        if self.transition_running or self.ftb_running:
            return
        with MotorGuard("studio:play_pgm"):
            try:
                self.pgm.set_rate(self.current_rate)
            except Exception as e:
                print("[StudioWindow.play_pgm]", e)
            try:
                if self._telao_is_open():
                    self.output.set_rate(self.current_rate)
            except Exception as e:
                print("[StudioWindow.play_pgm]", e)
            PgmTelaoMotor.transport(self, "play")
            try:
                self.pgm.set_muted(self.pgm_mute_btn.isChecked())
                if not self.pgm_mute_btn.isChecked():
                    self.pgm.set_volume(self.pgm_vol.value())
            except Exception as e:
                print("[StudioWindow.play_pgm]", e)
            if self.pgm_path:
                self.set_live_status("LIVE")
            self.update_deck_borders()
            QTimer.singleShot(150, lambda: self.apply_telao_aspect(force_bind=False))


    def pause_pgm(self):
        """Pause PGM + TELÃO juntos."""
        if self.transition_running or self.ftb_running:
            return
        with MotorGuard("studio:pause_pgm"):
            PgmTelaoMotor.transport(self, "pause")
            self.update_deck_borders()


    def stop_all(self):
        if self.transition_running:
            self.transition_timer.stop()
            self.transition_running = False
        if self.ftb_running:
            self.ftb_timer.stop()
            self.ftb_running = False
        self.trans_state.setText("")
        self.pgm.stop()
        self.output.stop()
        self.pvw.stop()
        try:
            self.pgm_aspect.clear_still()
            self.pvw_aspect.clear_still()
            self.output_window.aspect.clear_still()
        except Exception as e:
            print("[cut stop decks]", e)
        self.set_live_status("OFFLINE")
        self.update_deck_borders()

    def set_pgm_volume(self, v):
        if not self.transition_running and not self.ftb_running:
            self.pgm.set_volume(v)

    def _on_pgm_slider_pressed(self):
        self._seeking_pgm = True
        try:
            self._pgm_was_playing_before_seek = bool(self.pgm.is_playing())
        except Exception:
            self._pgm_was_playing_before_seek = False
        # congela o par enquanto o usuário escolhe o ponto (sem fantasma)
        try:
            self.pgm.pause()
        except Exception:
            pass
        try:
            if self._telao_is_open():
                self.output.pause()
        except Exception:
            pass

    def seek_pgm(self, v, _retry=0, _path=None):
        """Timeline: arraste = só PGM (leve). Release = PgmTelaoMotor.seek_pair."""
        if self.transition_running or self.ftb_running:
            return
        if self.pgm_kind != "video":
            return
        self._seeking_pgm = True
        self._seek_guard_until = time.time() + 2.0
        if _path is not None and _path != self.pgm_path:
            return  # mídia trocou: retry antigo não seeka o vídeo novo
        leng = StudioTimelineMotor.safe_length(self.pgm)
        if leng <= 0:
            if _retry < 20:  # teto ~3s (stream/live sem duração não gira p/ sempre)
                try:
                    QTimer.singleShot(150, lambda vv=v, r=_retry + 1, pp=self.pgm_path:
                                      self.seek_pgm(vv, _retry=r, _path=pp))
                except Exception as e:
                    print("[seek pgm retry]", e)
            return
        v = max(0, min(1000, int(v)))
        t_ms = StudioTimelineMotor.clamp_ms(int(leng * v / 1000), leng)
        self._last_pgm_seek_ms = t_ms
        try:
            self.pgm.set_time(t_ms, exact=True)
        except Exception as e:
            print("[StudioWindow.seek_pgm]", e)

    def _seek_pgm_release(self):
        """Soltou: seek_pair (PGM exact → TELÃO no time real do PGM) + play se preciso."""
        # respeita o estado real: pausado antes do arraste = continua pausado
        was = bool(getattr(self, "_pgm_was_playing_before_seek", False))
        self._seek_guard_until = time.time() + 1.5
        with MotorGuard("timeline:pgm-release"):
            leng = StudioTimelineMotor.safe_length(self.pgm)
            vv = max(0, min(1000, int(self.slider.value())))
            t_ms = StudioTimelineMotor.clamp_ms(int(leng * vv / 1000), leng) if leng > 0 else 0
            self._last_pgm_seek_ms = t_ms
            # um único caminho canônico — sem multi-seek / sem flash
            PgmTelaoMotor.seek_pair(self, t_ms, resume=True if was else None)
            self._pgm_was_playing_before_seek = False


    def seek_pvw(self, v, _retry=0, _path=None):
        """Timeline PVW (Studio) — seek preciso; nunca troca item da playlist."""
        if self.pvw_kind != "video":
            return
        if _path is not None and _path != self.pvw_path:
            return
        self._seeking_pvw = True
        ok = StudioTimelineMotor.seek_ratio(self.pvw, v, mirror=None)
        if not ok and _retry < 20:
            try:
                QTimer.singleShot(150, lambda vv=v, r=_retry + 1, pp=self.pvw_path:
                                  self.seek_pvw(vv, _retry=r, _path=pp))
            except Exception as e:
                print("[seek pvw retry]", e)

    def _seek_pvw_release(self):
        self._seeking_pvw = False
        with MotorGuard("timeline:pvw-release"):
            self.seek_pvw(self.slider_pvw.value())

    def seek_relative(self, sec):
        if self.transition_running or self.ftb_running:
            return
        if self.pgm_kind != "video":
            return
        self._seek_guard_until = time.time() + 1.5
        try:
            was = bool(self.pgm.is_playing())
        except Exception:
            was = True
        try:
            cur = max(0, int(self.pgm.time() or 0))
        except Exception:
            cur = 0
        t_ms = max(0, cur + int(float(sec) * 1000))
        try:
            leng = StudioTimelineMotor.safe_length(self.pgm)
            if leng > 0:
                t_ms = StudioTimelineMotor.clamp_ms(t_ms, leng)
        except Exception:
            pass
        PgmTelaoMotor.seek_pair(self, t_ms, resume=True if was else None)

    def prev_item(self):
        row = self.playlist.currentRow()
        if row > 0:
            self.playlist.setCurrentRow(row - 1)
            self.on_playlist_clicked(self.playlist.item(row - 1))

    def next_item(self):
        row = self.playlist.currentRow()
        if row < self.playlist.count() - 1:
            self.playlist.setCurrentRow(row + 1)
            self.on_playlist_clicked(self.playlist.item(row + 1))

    def play_next_auto(self):
        """Avança para o próximo item da playlist (ou loop do atual)."""
        # anti-spam (update_status roda ~12x/s)
        now = time.time()
        last = float(getattr(self, "_last_auto_next_ts", 0) or 0)
        if now - last < 1.2:
            return
        self._last_auto_next_ts = now

        if self.transition_running or self.ftb_running:
            return
        if self.loop_current and self.pgm_path:
            try:
                self.pgm.load(self.pgm_path, autoplay=False)
                if self._telao_is_open():
                    self.output.load(self.pgm_path, autoplay=False)
                self.pgm.set_rate(self.current_rate)
                try:
                    self.output.set_rate(self.current_rate)
                except Exception as e:
                    print("[StudioWindow.play_next_auto]", e)
                self._apply_in_point(self.pgm_path)
                self.pgm.play()
                if self._telao_is_open():
                    self.output.play()
            except Exception as e:
                print("[play_next loop]", e)
            return
        if not getattr(self, "auto_next", True):
            self.set_live_status("FIM")
            return
        # parte do item NO AR (pgm_path); seleção é só fallback —
        # clicar outro item p/ preparar o PVW não muda a sequência
        row = -1
        try:
            for i in range(self.playlist.count()):
                it = self.playlist.item(i)
                if it and it.data(Qt.UserRole) == self.pgm_path:
                    row = i
                    break
        except Exception as e:
            print("[play_next row]", e)
            row = -1
        if row < 0:
            try:
                row = int(self.playlist.currentRow())
            except Exception:
                row = -1
        if row < 0:
            self.set_live_status("FIM")
            return
        if row >= self.playlist.count() - 1:
            self.set_live_status("FIM")
            return
        next_row = row + 1
        try:
            item = self.playlist.item(next_row)
            path = item.data(Qt.UserRole) if item is not None else None
        except Exception:
            path = None
        if not path:
            self.set_live_status("FIM")
            return
        try:
            self.playlist.setCurrentRow(next_row)
        except Exception as e:
            print("[StudioWindow.play_next_auto]", e)
        # carrega e corta direto (mais confiável que só take())
        self._fader_cancel_if_active()
        try:
            self.load_pvw(path)
        except Exception as e:
            print("[play_next pvw]", e)
        try:
            if not getattr(self, "modo_ppt", False):
                self._do_cut(path)
            else:
                # PPT: não usa auto da playlist studio
                pass
        except Exception as e:
            print("[play_next cut]", e)
            try:
                self.take()
            except Exception as e:
                print("[StudioWindow.play_next_auto]", e)

    def set_live_status(self, status):
        if status == "LIVE":
            self.live.setText("● LIVE")
            self.live.setStyleSheet("color:#46D369;font-weight:900;")
        elif status == "FIM":
            self.live.setText("● FIM")
            self.live.setStyleSheet("color:#F0A020;font-weight:800;")
        else:
            self.live.setText("● OFFLINE")
            self.live.setStyleSheet("color:#F0A020;font-weight:800;")

    def update_status(self):
        try:
            self._comp_tick_housekeeping()
        except Exception:
            pass
        if self.transition_running or self.ftb_running:
            return
        try:
            self._inputs_update_vu_badges()
        except Exception:
            pass
        # libera flag de seek se o usuário não está mais segurando a timeline
        try:
            if not self.slider.isSliderDown():
                self._seeking_pgm = False
        except Exception:
            pass
        try:
            if not self.slider_pvw.isSliderDown():
                self._seeking_pvw = False
        except Exception:
            pass

        # Timeline PGM
        is_pgm_vid = (self.pgm_kind == "video") or (
            bool(self.pgm_path) and media_kind(self.pgm_path or "") == "video"
        )
        leng = 0
        cur = 0
        if is_pgm_vid:
            try:
                leng = int(self.pgm.length() or 0)
            except Exception:
                leng = 0
            try:
                cur = int(self.pgm.time() or 0)
            except Exception:
                cur = 0
            if leng <= 0:
                try:
                    leng = int(getattr(self.pgm, "_last_len_ms", 0) or 0)
                except Exception:
                    pass
        seeking_pgm = bool(getattr(self, "_seeking_pgm", False))
        try:
            seeking_pgm = seeking_pgm or bool(self.slider.isSliderDown())
        except Exception:
            pass
        if is_pgm_vid and leng > 0 and not seeking_pgm:
            try:
                self.slider.blockSignals(True)
                self.slider.setValue(int(max(0, min(1000, cur * 1000 / max(1, leng)))))
                self.slider.blockSignals(False)
            except Exception:
                pass
        try:
            self.time_current.setText(self.format_time(cur))
            self.time_total.setText(self.format_time(leng))
        except Exception:
            pass
        try:
            self.pgm_time_hud.setVisible(bool(is_pgm_vid))
            self.slider.setEnabled(bool(is_pgm_vid))
            self.slider.setVisible(True)
        except Exception:
            pass
        rem = max(0, leng - cur) if leng > 0 else 0
        if is_pgm_vid:
            try:
                self.pgm_time_hud.setText(
                    f"{self.format_time_hud(cur)}  /  {self.format_time_hud(rem)}  /  {self.format_time_hud(leng)}"
                )
            except Exception:
                pass

        # Timeline PVW
        is_pvw_vid = (self.pvw_kind == "video") or (
            bool(self.pvw_path) and media_kind(self.pvw_path or "") == "video"
        )
        leng_p = 0
        cur_p = 0
        if is_pvw_vid:
            try:
                leng_p = int(self.pvw.length() or 0)
            except Exception:
                leng_p = 0
            try:
                cur_p = int(self.pvw.time() or 0)
            except Exception:
                cur_p = 0
        seeking_pvw = bool(getattr(self, "_seeking_pvw", False))
        try:
            seeking_pvw = seeking_pvw or bool(self.slider_pvw.isSliderDown())
        except Exception:
            pass
        if is_pvw_vid and leng_p > 0 and not seeking_pvw:
            try:
                self.slider_pvw.blockSignals(True)
                self.slider_pvw.setValue(int(max(0, min(1000, cur_p * 1000 / max(1, leng_p)))))
                self.slider_pvw.blockSignals(False)
            except Exception:
                pass
        try:
            self.time_current_pvw.setText(self.format_time(cur_p))
            self.time_total_pvw.setText(self.format_time(leng_p))
            self.pvw_time_hud.setVisible(bool(is_pvw_vid))
            self.slider_pvw.setEnabled(bool(is_pvw_vid))
        except Exception:
            pass
        rem_p = max(0, leng_p - cur_p) if leng_p > 0 else 0
        if is_pvw_vid:
            try:
                self.pvw_time_hud.setText(
                    f"{self.format_time_hud(cur_p)}  /  {self.format_time_hud(rem_p)}  /  {self.format_time_hud(leng_p)}"
                )
            except Exception:
                pass

        # Auto-próximo: fim de vídeo (por posição ou eof), com debounce
        _guard = float(getattr(self, "_seek_guard_until", 0) or 0)
        if (not seeking_pgm) and time.time() >= _guard and is_pgm_vid and self.pgm_path:
            try:
                marks = self._get_marks(self.pgm_path)
            except Exception:
                marks = {}
            near_end = bool(leng > 500 and cur >= max(0, leng - 200))
            ended = False
            try:
                ended = bool(self.pgm.ended())
            except Exception:
                ended = False
            playing = False
            try:
                playing = bool(self.pgm.is_playing())
            except Exception:
                playing = False
            out_hit = marks.get("out") is not None and cur >= marks["out"]
            # terminou: out-point/near-end só TOCANDO (pausado perto do fim
            # não corta sozinho); eof confirmado também avança. PPT tem
            # navegação própria — auto-next aqui pularia um slide.
            if not getattr(self, "modo_ppt", False) and (
                (playing and (out_hit or near_end))
                or (ended and not playing and leng > 500 and cur >= leng - 300)
            ):
                self.play_next_auto()

        self.update_deck_borders()


    def _path_has_native_audio(self, path, deck=None):
        """True se houver faixa de áudio (foto/PDF/slide = False)."""
        if not path:
            return False
        try:
            kind = media_kind(path)
        except Exception:
            kind = None
        if kind in ("image", "pdf", "slide"):
            return False
        if kind == "audio":
            return True
        if kind != "video":
            return False

        cache = getattr(self, "_audio_track_cache", None)
        if cache is None:
            self._audio_track_cache = {}
            cache = self._audio_track_cache
        key = str(path)

        def _from_tracks(tracks):
            if not tracks:
                return None
            for tr in tracks:
                try:
                    typ = str(tr.get("type", "") if isinstance(tr, dict) else getattr(tr, "type", "")).lower()
                    if typ == "audio":
                        return True
                except Exception:
                    pass
            # lista veio mas sem audio
            return False

        # deck atual (preferencial)
        try:
            pl = getattr(deck, "player", None) if deck is not None else None
            if pl is not None:
                tracks = None
                try:
                    tracks = pl.track_list
                except Exception:
                    try:
                        tracks = pl._get_property("track-list")
                    except Exception:
                        tracks = None
                got = _from_tracks(tracks)
                if got is True:
                    cache[key] = True
                    return True
                if got is False:
                    cache[key] = False
                    return False
                # propriedades auxiliares
                try:
                    aid = pl._get_property("aid")
                    if aid not in (None, False, "no", "false", 0, "0"):
                        cache[key] = True
                        return True
                except Exception:
                    pass
        except Exception:
            pass

        if key in cache:
            return bool(cache[key])

        # probe aux (uma vez)
        aux = None
        try:
            aux = create_mpv_aux()
            if aux is not None:
                try:
                    aux.loadfile(str(path), "replace")
                except Exception:
                    try:
                        aux.play(str(path))
                    except Exception:
                        pass
                import time as _t
                _t.sleep(0.2)
                tracks = None
                try:
                    tracks = aux.track_list
                except Exception:
                    try:
                        tracks = aux._get_property("track-list")
                    except Exception:
                        tracks = None
                got = _from_tracks(tracks)
                if got is not None:
                    cache[key] = bool(got)
                    return bool(got)
                try:
                    aid = aux._get_property("aid")
                    if aid not in (None, False, "no", "false", 0, "0"):
                        cache[key] = True
                        return True
                except Exception:
                    pass
        except Exception:
            pass
        finally:
            try:
                if aux is not None:
                    aux.terminate()
            except Exception:
                pass

        # vídeo sem confirmação: assume COM áudio (maioria dos casos);
        # foto já foi barrada. se for mudo, o peak/volume quieto fica baixo.
        cache[key] = True
        return True

    def _deck_is_audible(self, deck, kind, path, mute_btn):
        """True se o deck deve ter VU (mídia com áudio em reprodução)."""
        if deck is None or not path:
            return False
        if kind not in ("video", "audio"):
            return False
        try:
            if media_kind(path) in ("image", "pdf", "slide"):
                return False
        except Exception:
            pass
        try:
            pl = getattr(deck, "player", None)
            if pl is not None and bool(getattr(pl, "pause", False)):
                return False
        except Exception:
            pass
        if getattr(deck, "_user_muted", False):
            return False
        try:
            if mute_btn is not None and mute_btn.isChecked():
                return False
        except Exception:
            pass
        try:
            if not getattr(deck, "media_path", None):
                return False
        except Exception:
            pass
        return True

    def _update_realtime_vu(self):
        """VU tempo real — NÃO toca no sync PGM↔TELÃO.

        Fontes (usa o maior nível válido):
          1) RMS do arquivo na posição atual (PyAV) — intensidade real da mídia
          2) Loopback WASAPI (o que sai no alto-falante)
          3) MPV af-metadata (astats)
        """
        if getattr(self, "transition_running", False):
            return  # VU (mpv props/file probe) fora do fade
        eng = getattr(self, "_vu_engine", None)
        eng_lvl = None
        try:
            if eng is not None:
                eng_lvl = eng.level()
        except Exception:
            eng_lvl = None

        file_probe = getattr(self, "_file_vu", None)

        def level_of(deck, kind, path, mute_btn, vol_slider, use_engine=False):
            if deck is None:
                return 0.0
            if not path:
                path = getattr(deck, "media_path", None)
            if not path:
                return 0.0
            try:
                if media_kind(path) in ("image", "pdf", "slide"):
                    return 0.0
            except Exception:
                pass
            try:
                pl = getattr(deck, "player", None)
                if pl is not None and bool(getattr(pl, "pause", False)):
                    return 0.0
            except Exception:
                pass
            if getattr(deck, "_user_muted", False):
                return 0.0
            try:
                if mute_btn is not None and mute_btn.isChecked():
                    return 0.0
            except Exception:
                pass
            vol = 1.0
            try:
                if vol_slider is not None:
                    vol = max(0.0, min(1.0, float(vol_slider.value()) / 100.0))
            except Exception:
                vol = 1.0
            if vol <= 0.001:
                return 0.0

            levels = []

            # 1) RMS real do arquivo na posição do playhead
            try:
                if file_probe is not None and path:
                    t_sec = 0.0
                    try:
                        t_ms = deck.time() if hasattr(deck, "time") else None
                        if t_ms is not None:
                            t_sec = max(0.0, float(t_ms) / 1000.0)
                        else:
                            pl = getattr(deck, "player", None)
                            if pl is not None:
                                t_sec = float(getattr(pl, "time_pos", 0) or 0)
                    except Exception:
                        t_sec = 0.0
                    fv = file_probe.level_at(str(path), t_sec)
                    if fv is not None and float(fv) > 0.0005:
                        levels.append(float(fv))
            except Exception:
                pass

            # 2) loopback
            if use_engine and eng_lvl is not None and float(eng_lvl) > 0.0005:
                levels.append(float(eng_lvl))

            # 3) MPV metadata — reaplica filtro periodicamente
            try:
                import time as _t
                last_af = float(getattr(deck, "_vu_af_t", 0) or 0)
                now = _t.time()
                if (not getattr(deck, "_vu_meter_on", False)) or (now - last_af > 2.0):
                    deck._vu_meter_on = False
                    deck.enable_vu_meter()
                    deck._vu_af_t = now
                peak = deck.read_vu_level()
                if peak is not None and float(peak) > 0.0005:
                    levels.append(float(peak))
            except Exception:
                pass

            if not levels:
                return 0.0
            base = max(levels)
            return max(0.0, min(1.0, base * (0.30 + 0.70 * vol)))

        try:
            # pré-calcula envelope no PVW (não durante import em massa)
            if (
                file_probe is not None
                and getattr(self, "pvw_path", None)
                and not getattr(self, "_import_busy", False)
            ):
                file_probe.request_build(self.pvw_path)
        except Exception:
            pass
        try:
            self.pvw_meter.set_level(level_of(
                getattr(self, "pvw", None),
                getattr(self, "pvw_kind", None),
                getattr(self, "pvw_path", None),
                getattr(self, "pvw_mute_btn", None),
                getattr(self, "pvw_vol", None),
                use_engine=False,
            ))
        except Exception:
            pass
        try:
            # pré-aquece envelope assim que houver path no PGM
            try:
                if file_probe is not None and getattr(self, "pgm_path", None):
                    file_probe.request_build(self.pgm_path)
            except Exception:
                pass
            base = level_of(
                getattr(self, "pgm", None),
                getattr(self, "pgm_kind", None),
                getattr(self, "pgm_path", None),
                getattr(self, "pgm_mute_btn", None),
                getattr(self, "pgm_vol", None),
                use_engine=True,
            )
            if hasattr(self, "audio_meter") and self.audio_meter is not None:
                self.audio_meter.set_level(base)
            if hasattr(self, "vu_l") and self.vu_l is not None:
                self.vu_l.set_level(min(1.0, base * 1.06))
            if hasattr(self, "vu_r") and self.vu_r is not None:
                self.vu_r.set_level(min(1.0, base * 0.94))
        except Exception:
            pass
        try:
            import time as _t
            now = _t.time()
            last = float(getattr(self, "_vu_dbg_t", 0) or 0)
            if now - last >= 1.0:
                self._vu_dbg_t = now
                be = getattr(eng, "_backend", None) if eng is not None else "no-eng"
                n_env = 0
                try:
                    if file_probe is not None and getattr(self, "pgm_path", None):
                        pp = split_media_ref(str(self.pgm_path))[0]
                        n_env = len(file_probe._cache.get(pp, []) or [])
                except Exception:
                    n_env = -1
                print(
                    f"[VU] eng={eng_lvl!r} env_slices={n_env} "
                    f"pgm_kind={getattr(self,'pgm_kind',None)!r} "
                    f"path={bool(getattr(self,'pgm_path',None))} backend={be}"
                )
        except Exception:
            pass

    def _start_vu_timer(self):
        if getattr(self, "_vu_timer", None) is not None:
            try:
                if self._vu_timer.isActive():
                    return
            except Exception:
                pass
        self._vu_timer = QTimer(self)
        # 50ms: suficiente para VU e não sobrecarrega UI/PGM/TELÃO
        self._vu_timer.setInterval(60)
        self._vu_timer.timeout.connect(self._update_realtime_vu)
        self._vu_timer.start()

    def _read_deck_audio_level(self, deck):
        """Nível 0..1 em tempo real (astats/peak). None se ainda não houver medição."""
        if deck is None:
            return None
        try:
            if not getattr(deck, "_vu_meter_on", False):
                deck.enable_vu_meter()
        except Exception:
            pass
        try:
            return deck.read_vu_level()
        except Exception:
            return None


    @staticmethod
    def format_time(ms):
        if ms is None:
            return "--:--"
        s = max(0, int(ms / 1000))
        h, rem = divmod(s, 3600)
        m, s = divmod(rem, 60)
        return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

    @staticmethod
    def format_time_hud(ms):
        """Sempre HH:MM:SS como no vMix (overlay do moderador)."""
        if ms is None:
            return "00:00:00"
        s = max(0, int(ms / 1000))
        h, rem = divmod(s, 3600)
        m, s = divmod(rem, 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

    def _on_telao_geometry_change(self):
        """Geometria do TELÃO mudou — reaplica proporção/resolução escolhidas."""
        try:
            if not self._telao_is_open():
                return
            self._apply_telao_format()
        except Exception as e:
            print("[StudioWindow._on_telao_geometry_change]", e)


    def _telao_after_fullscreen_open(self):
        """Compat: delega ao fluxo limpo do toggle."""
        try:
            self._apply_telao_format()
        except Exception:
            pass
        path = getattr(self, "pgm_path", None)
        if path:
            try:
                self._push_pgm_to_telao_clean(path)
            except Exception as e:
                print("[push telao]", e)


    def _fullscreen_btn_alive(self):
        """Garante que o botão Fullscreen nunca fica morto/desabilitado."""
        try:
            self.output_button.setEnabled(True)
            self.output_button.setVisible(True)
            # re-aplica estilo do objectName atual
            self.output_button.setStyle(self.output_button.style())
        except Exception:
            pass

    def _telao_really_open(self):
        """Estado real do TELÃO (evita flag zumbi que mata o botão)."""
        vis = False
        try:
            vis = bool(self.output_window.isVisible())
        except Exception:
            vis = False
        flag = bool(getattr(self, "_telao_user_open", False))
        if flag and not vis:
            # zumbi: flag diz aberto, janela sumiu → corrige
            self._telao_user_open = False
            return False
        if vis:
            self._telao_user_open = True
            return True
        self._telao_user_open = False
        return False

    def toggle_output(self):
        """ISOLADO — abre/fecha TELÃO. Nunca deixa o botão parar de responder."""
        self._fullscreen_btn_alive()

        now = time.time()
        # debounce curto; se estado zumbi, ignora debounce e age
        zombie_clear = False
        try:
            flag = bool(getattr(self, "_telao_user_open", False))
            vis = bool(self.output_window.isVisible())
            zombie_clear = flag and not vis
        except Exception:
            zombie_clear = False
        if not zombie_clear:
            if now - float(getattr(self, "_telao_toggle_guard", 0) or 0) < 0.25:
                self._fullscreen_btn_alive()
                return
        self._telao_toggle_guard = now

        is_open = self._telao_really_open()

        # ----- FECHAR -----
        if is_open:
            self._telao_user_open = False
            try:
                self._stop_pgm_telao_clock_sync()
            except Exception as e:
                log_rate_limited("StudioWindow.toggle_output", e)
            try:
                self.output.pause()
            except Exception as e:
                log_rate_limited("StudioWindow.toggle_output", e)
            try:
                ov = getattr(self, "telao_cam_overlay", None)
                if ov is not None:
                    ov.hide()
            except Exception as e:
                log_rate_limited("StudioWindow.toggle_output", e)
            try:
                self._close_extra_telao_windows()
            except Exception as e:
                log_rate_limited("StudioWindow.toggle_output", e)
            try:
                ow = self.output_window
                if ow.isFullScreen():
                    ow.showNormal()
                ow.hide()
            except Exception:
                try:
                    self.output_window.hide()
                except Exception as e:
                    log_rate_limited("StudioWindow.toggle_output", e)
            try:
                self.output_button.setText("Fullscreen")
                self.output_button.setObjectName("telaoBtnOff")
            except Exception as e:
                log_rate_limited("StudioWindow.toggle_output", e)
            try:
                self.output_state.setText("TELÃO: fechado")
            except Exception as e:
                log_rate_limited("StudioWindow.toggle_output", e)
            self._fullscreen_btn_alive()
            return

        # ----- ABRIR -----
        self._telao_user_open = True
        try:
            data = None
            try:
                data = self.monitor_combo.currentData()
            except Exception:
                data = None
            try:
                if data == "todos":
                    try:
                        self._open_telao_all_monitors()
                    except Exception as e:
                        print("[Fullscreen todos]", e)
                        idx = self._safe_telao_monitor_index()
                        self.output_window.move_to_screen(idx, fullscreen=True)
                else:
                    try:
                        idx = self._safe_telao_monitor_index(data)
                    except Exception:
                        idx = self._safe_telao_monitor_index()
                    try:
                        self._close_extra_telao_windows()
                    except Exception as e:
                        log_rate_limited("StudioWindow.toggle_output", e)
                    self.output_window.move_to_screen(int(idx), fullscreen=True)
                    try:
                        self.output_state.setText("TELÃO: Monitor %d" % (int(idx) + 1))
                    except Exception as e:
                        log_rate_limited("StudioWindow.toggle_output", e)
            except Exception as e:
                print("[Fullscreen place]", e)

            # confirma se realmente abriu
            try:
                vis2 = bool(self.output_window.isVisible())
            except Exception:
                vis2 = False
            if not vis2:
                # retry 1x
                try:
                    idx = self._safe_telao_monitor_index()
                    self.output_window.move_to_screen(int(idx), fullscreen=True)
                    vis2 = bool(self.output_window.isVisible())
                except Exception:
                    vis2 = False
            if not vis2:
                self._telao_user_open = False
                try:
                    self.output_state.setText("TELÃO: falha ao abrir — tente de novo")
                except Exception as e:
                    log_rate_limited("StudioWindow.toggle_output", e)
                self._fullscreen_btn_alive()
                return

            try:
                self.output_button.setText("Fullscreen")
                self.output_button.setObjectName("telaoBtnOn")
            except Exception as e:
                log_rate_limited("StudioWindow.toggle_output", e)
            self._fullscreen_btn_alive()

            def _after_open():
                if not getattr(self, "_telao_user_open", False):
                    return
                # 1 format + 1 push (dois pushes = duas piscadas)
                try:
                    self._apply_telao_format()
                except Exception as e:
                    log_rate_limited("StudioWindow.toggle_output", e)
                path = getattr(self, "pgm_path", None)
                if path:
                    try:
                        self._push_pgm_to_telao_clean(path)
                    except Exception as e:
                        print("[telao push]", e)
                try:
                    self._start_pgm_telao_clock_sync()
                except Exception as e:
                    log_rate_limited("StudioWindow.toggle_output", e)
                try:
                    self._ensure_telao_watchdog()
                except Exception as e:
                    print("[telao sync]", e)
                try:
                    self._restore_cam_overlay_on_telao()
                except Exception as e:
                    log_rate_limited("StudioWindow.toggle_output", e)
                self._fullscreen_btn_alive()

            QTimer.singleShot(60, _after_open)
        except Exception as e:
            print("[toggle_output open]", e)
            try:
                if self.output_window.isVisible():
                    self._telao_user_open = True
                    self._start_pgm_telao_clock_sync()
                    self.output_button.setObjectName("telaoBtnOn")
                else:
                    self._telao_user_open = False
                    self.output_button.setObjectName("telaoBtnOff")
            except Exception:
                self._telao_user_open = False
            try:
                self.output_state.setText("TELÃO: erro — %s" % e)
            except Exception as e:
                log_rate_limited("StudioWindow.toggle_output", e)
            self._fullscreen_btn_alive()


    def _ensure_telao_watchdog(self):
        """Sob stress: se TELÃO está aberto, mantém sync vivo (sem reabrir janela)."""
        if getattr(self, "_telao_watchdog", None) is None:
            self._telao_watchdog = QTimer(self)
            self._telao_watchdog.setInterval(1500)
            self._telao_watchdog.timeout.connect(self._telao_watchdog_tick)
        if not self._telao_watchdog.isActive():
            self._telao_watchdog.start()

    def _telao_watchdog_tick(self):
        """BLINDADO — só recupera timer/janela; não faz push agressivo."""
        if self._comp_covers_pgm():
            return  # v3.0.0: sem deck de telão p/ vigiar
        try:
            if not getattr(self, "_telao_user_open", False):
                if getattr(self, "_telao_watchdog", None) and self._telao_watchdog.isActive():
                    self._telao_watchdog.stop()
                return
            if getattr(self, "_pgm_telao_pushing", False):
                return
            # NÃO reabre sozinho (brigava com o botão). Só corrige flag se janela sumiu.
            try:
                if not self.output_window.isVisible():
                    self._telao_user_open = False
                    try:
                        self.output_button.setObjectName("telaoBtnOff")
                        self._fullscreen_btn_alive()
                    except Exception:
                        pass
                    return
            except Exception:
                pass
            try:
                tmr = getattr(self, "_pgm_telao_sync_timer", None)
                if tmr is not None and not tmr.isActive():
                    self._start_pgm_telao_clock_sync()
            except Exception:
                pass
            # só re-push se arquivo divergiu de verdade (não a cada tick)
            path = getattr(self, "pgm_path", None)
            if path and getattr(self, "pgm_kind", None) == "video":
                try:
                    same = PgmTelaoMotor.same_file(
                        getattr(self.output, "media_path", None), path
                    )
                    if not same:
                        now = time.time()
                        if now - float(getattr(self, "_last_watchdog_push", 0) or 0) > 3.0:
                            self._last_watchdog_push = now
                            self._push_pgm_to_telao_clean(path)
                except Exception as e:
                    print("[push telao]", e)
        except Exception:
            pass


    def toggle_modo_ppt(self, checked):
        """Troca Studio/vMix ↔ PPT sem derrubar TELÃO, sync nem mídia no ar."""
        with MotorGuard("modo-ppt"):
            try:
                if getattr(self, "transition_running", False):
                    # cancela de verdade (overlay/thread/volume), não só a flag
                    self._cancel_visual_transition()
            except Exception as e:
                print("[ppt toggle cancel transition]", e)
            try:
                if getattr(self, "ftb_running", False):
                    self.ftb_timer.stop()
                    self.ftb_running = False
            except Exception as e:
                print("[StudioWindow.toggle_modo_ppt]", e)
            try:
                if getattr(self, "ppt_fade_running", False):
                    self.ppt_fade_timer.stop()
                    self.ppt_fade_running = False
            except Exception as e:
                print("[StudioWindow.toggle_modo_ppt]", e)

            self.modo_ppt = bool(checked)
            if self.modo_ppt:
                try:
                    if getattr(self, "pvw", None) is not None \
                            and self.pvw_kind == "video":
                        self.pvw.pause()
                except Exception:
                    pass

            if self.modo_ppt:
                try:
                    self.modo_ppt_btn.setObjectName("pptButtonOn")
                    self.modo_ppt_btn.setStyle(self.modo_ppt_btn.style())
                except Exception as e:
                    print("[StudioWindow.toggle_modo_ppt]", e)
                try:
                    self.trans_state.setText("MODO PPT")
                except Exception as e:
                    print("[StudioWindow.toggle_modo_ppt]", e)
                try:
                    self.take_btn.setEnabled(False)
                    self.cut_btn.setEnabled(False)
                    self.transition_combo.setEnabled(False)
                    self.duration_spin.setEnabled(False)
                except Exception as e:
                    print("[StudioWindow.toggle_modo_ppt]", e)
                try:
                    row = self.playlist.currentRow()
                    if row < 0 and self.playlist.count() > 0:
                        row = 0
                        self.playlist.setCurrentRow(0)
                    if row >= 0:
                        path = self.playlist.item(row).data(Qt.UserRole)
                        self._ppt_anchor_row = row
                        self._ppt_pending_start_row = row
                        if path and not getattr(self, "pvw_path", None):
                            try:
                                self.load_pvw(path)
                            except Exception as e:
                                print("[ppt on load]", e)
                except Exception as e:
                    print("[ppt on]", e)
            else:
                try:
                    self.modo_ppt_btn.setObjectName("pptButtonOff")
                    self.modo_ppt_btn.setStyle(self.modo_ppt_btn.style())
                except Exception as e:
                    print("[StudioWindow.toggle_modo_ppt]", e)
                try:
                    self.trans_state.setText("")
                except Exception as e:
                    print("[StudioWindow.toggle_modo_ppt]", e)
                try:
                    self.take_btn.setEnabled(True)
                    self.cut_btn.setEnabled(True)
                    self.transition_combo.setEnabled(True)
                    self.duration_spin.setEnabled(True)
                except Exception as e:
                    print("[StudioWindow.toggle_modo_ppt]", e)
                try:
                    if self._telao_is_open() and getattr(self, "pgm_kind", None) == "video":
                        self._start_pgm_telao_clock_sync()
                        self._ensure_telao_watchdog()
                except Exception as e:
                    print("[telao sync]", e)

    def playlist_context_menu(self, pos):
        item = self.playlist.itemAt(pos)
        menu = QMenu(self)
        act_del = menu.addAction("Excluir")
        act_clear = menu.addAction("Limpar playlist")
        chosen = menu.exec(self.playlist.mapToGlobal(pos))
        if chosen == act_del:
            if item is not None:
                self.playlist.setCurrentItem(item)
            self.remove_selected()
        elif chosen == act_clear:
            self.clear_playlist()

    def _nav_key(self, direction):
        """Setas ↑↓←→ e PageUp/PageDown.
        Modo PPT: navega slides da playlist (PGM+TELÃO + próximo no PVW).
        Modo Studio: seek ±10s no vídeo do PGM.
        """
        if self.modo_ppt:
            self._ppt_advance(1 if direction > 0 else -1)
        else:
            # só esquerda/direita fazem seek; cima/baixo também buscam no studio
            self.seek_relative(10 if direction > 0 else -10)

    def _ppt_go_to_row(self, row, path=None, force_hard=False):
        """PPT: coloca o slide `row` no ar (PGM) e o próximo no PVW.
        force_hard=True (clique do mouse): CUT direto, sem fade — resposta imediata.
        Não abre TELÃO — só espelha se Fullscreen já estiver aberto.
        """
        n = self.playlist.count()
        if n <= 0:
            return
        try:
            row = int(row)
        except Exception:
            return
        if row < 0 or row >= n:
            return
        if path is None:
            try:
                path = self.playlist.item(row).data(Qt.UserRole)
            except Exception:
                path = None
        if not path:
            return
        self._ppt_anchor_row = row
        self._ppt_anchor_fresh = False
        self._ppt_pending_start_row = None
        try:
            self.playlist.setCurrentRow(row)
            self.playlist.scrollToItem(self.playlist.item(row))
        except Exception as e:
            print("[StudioWindow._ppt_go_to_row]", e)
        # cancela fade em andamento se for corte duro do mouse
        if force_hard and getattr(self, "ppt_fade_running", False):
            try:
                self.ppt_fade_timer.stop()
            except Exception as e:
                print("[StudioWindow._ppt_go_to_row]", e)
            self.ppt_fade_running = False
            try:
                self._set_deck_fade(1.0)
            except Exception as e:
                print("[StudioWindow._ppt_go_to_row]", e)
        use_fade = False
        if not force_hard:
            try:
                use_fade = (
                    bool(getattr(self, "modo_ppt", False))
                    and self.ppt_fade_cb.isChecked()
                    and self.ppt_speed.value() > 0
                    and bool(getattr(self, "pgm_path", None))
                )
            except Exception:
                use_fade = False
        if use_fade:
            self._start_ppt_fade(path, row)
        else:
            try:
                self._do_cut(path)
            except Exception as e:
                print("[ppt go_to_row]", e)
            try:
                QTimer.singleShot(30, lambda r=row: self._ppt_load_next_preview(r))
            except Exception as e:
                print("[StudioWindow._ppt_go_to_row]", e)
        try:
            self.trans_state.setText(f"PPT · slide {row+1}/{n}")
        except Exception as e:
            print("[StudioWindow._ppt_go_to_row]", e)

    def _ppt_current_index(self):
        """Índice do item no ar: âncora do clique > match PGM > seleção.
        Não consome _ppt_anchor_fresh (isso é feito em _ppt_advance).
        """
        n = self.playlist.count()
        if n <= 0:
            return -1
        anchor = getattr(self, "_ppt_anchor_row", None)
        if anchor is not None:
            try:
                a = int(anchor)
                if 0 <= a < n:
                    try:
                        p = self.playlist.item(a).data(Qt.UserRole)
                        if getattr(self, "_ppt_anchor_fresh", False):
                            return a
                        if self.pgm_path and p == self.pgm_path:
                            return a
                        if self.pgm_path is None:
                            return a
                    except Exception:
                        return a
            except Exception:
                pass
        if self.pgm_path:
            for i in range(n):
                try:
                    if self.playlist.item(i).data(Qt.UserRole) == self.pgm_path:
                        return i
                except Exception:
                    pass
        row = self.playlist.currentRow()
        return row if row >= 0 else 0


        # === PPT ISOLADO — sequência de slides; não misturar com timeline Studio ===
    def _ppt_advance(self, step):
        """Avança/volta na playlist (Modo PPT).
        Prioridade:
          1) seleção do mouse diferente do PGM → vai para a seleção
          2) pending/fresh do clique
          3) passo normal a partir do item no ar
        """
        if self.ppt_fade_running and not getattr(self, "_ppt_anchor_fresh", False):
            return
        n = self.playlist.count()
        if n <= 0:
            return

        def _idx_of_path(path):
            if not path:
                return -1
            for i in range(n):
                try:
                    if self.playlist.item(i).data(Qt.UserRole) == path:
                        return i
                except Exception:
                    pass
            return -1

        # 1) Linha selecionada na lista ≠ o que está no PGM → honra o mouse
        try:
            sel = int(self.playlist.currentRow())
        except Exception:
            sel = -1
        pgm_idx = _idx_of_path(getattr(self, "pgm_path", None))
        if sel >= 0 and sel != pgm_idx and (
            getattr(self, "_ppt_pending_start_row", None) is not None
            or getattr(self, "_ppt_anchor_fresh", False)
            or getattr(self, "_ppt_anchor_row", None) == sel
        ):
            self._ppt_pending_start_row = None
            self._ppt_anchor_fresh = False
            self._ppt_go_to_row(sel, force_hard=True)
            return

        # 2) Pending / fresh
        pending = getattr(self, "_ppt_pending_start_row", None)
        fresh = bool(getattr(self, "_ppt_anchor_fresh", False))
        if pending is not None or fresh:
            try:
                a = int(pending if pending is not None else self._ppt_anchor_row)
            except Exception:
                a = -1
            self._ppt_pending_start_row = None
            self._ppt_anchor_fresh = False
            if 0 <= a < n:
                self._ppt_go_to_row(a, force_hard=True)
                return

        # 3) Navegação normal a partir do que está no ar
        row = pgm_idx if pgm_idx >= 0 else self._ppt_current_index()
        if row < 0:
            row = max(0, sel)
        novo = max(0, min(n - 1, row + int(step)))
        if novo == row:
            try:
                self.trans_state.setText(
                    "PPT · fim da apresentação" if step > 0 else "PPT · início da apresentação")
            except Exception:
                pass
            return
        self._ppt_go_to_row(novo)


    def _ppt_load_next_preview(self, current_row):
        """No Modo PPT: PVW fica com o PRÓXIMO slide (prévia)."""
        n = self.playlist.count()
        nxt = current_row + 1
        if nxt < n:
            it = self.playlist.item(nxt)
            if it is not None:
                self.load_pvw(it.data(Qt.UserRole))
        else:
            # último item: PVW mostra o próprio atual
            if 0 <= current_row < n:
                it = self.playlist.item(current_row)
                if it is not None:
                    self.load_pvw(it.data(Qt.UserRole))
            self.pvw_state.setText("PVW: fim da playlist")

    def _start_ppt_fade(self, path, novo_row):
        """Fade estilo PowerPoint: escurece → troca → clareia."""
        self.ppt_fade_running = True
        self.ppt_fade_target = (path, novo_row)
        self.ppt_fade_phase = "out"
        self.ppt_fade_current = 0
        ms = sanitize_fade_ms(self.ppt_speed.value())
        self.ppt_fade_steps = max(8, ms // 30)
        self.trans_state.setText("→ FADE PPT")
        self.ppt_fade_timer.start(30)

    @staticmethod
    def _ease_smooth(t):
        t = max(0.0, min(1.0, float(t)))
        return t * t * (3.0 - 2.0 * t)

    def _ppt_fade_step(self):
        if not self.ppt_fade_running:
            self.ppt_fade_timer.stop()
            return
        steps = max(1, self.ppt_fade_steps)
        progress = self._ease_smooth(self.ppt_fade_current / steps)
        if self.ppt_fade_phase == "out":
            self._set_deck_fade(1.0 - progress)
            try:
                if self.pgm_kind == "video" and not self.pgm._user_muted:
                    self.pgm.set_volume(int(self.pgm_vol.value() * (1.0 - progress)))
            except Exception as e:
                print("[StudioWindow._ppt_fade_step]", e)
            if self.ppt_fade_current >= steps:
                path, novo = self.ppt_fade_target
                self.playlist.setCurrentRow(novo)
                try:
                    self.playlist.scrollToItem(self.playlist.item(novo))
                except Exception as e:
                    print("[StudioWindow._ppt_fade_step]", e)
                if path:
                    self._do_cut(path)
                self._ppt_load_next_preview(novo)
                self.ppt_fade_phase = "in"
                self.ppt_fade_current = 0
                self._set_deck_fade(0.0)
                return
        else:
            self._set_deck_fade(progress)
            try:
                if self.pgm_kind == "video" and not self.pgm._user_muted:
                    self.pgm.set_volume(int(self.pgm_vol.value() * progress))
            except Exception as e:
                print("[StudioWindow._ppt_fade_step]", e)
            if self.ppt_fade_current >= steps:
                self._set_deck_fade(1.0)
                try:
                    if self.pgm_kind == "video":
                        self.pgm.set_volume(self.pgm_vol.value())
                except Exception as e:
                    print("[StudioWindow._ppt_fade_step]", e)
                self.ppt_fade_running = False
                self.ppt_fade_timer.stop()
                self.trans_state.setText("MODO PPT")
                return
        self.ppt_fade_current += 1

    def _set_deck_fade(self, opacity):
        """Opacidade no PGM + TELÃO (still ou vídeo) — só visual, não mexe no motor."""
        op = max(0.0, min(1.0, float(opacity)))
        if getattr(self, "_comp_active", False) and self._comp_widget is not None:
            # FTB/PPT pelo nível de preto do shader (PGM+telão juntos)
            self._comp_widget.set_black(1.0 - op)
            return
        for aspect in (self.pgm_aspect, self.output_window.aspect):
            try:
                target = aspect.still if aspect._mode == "still" else aspect.video
                effect = target.graphicsEffect()
                if effect is None or not isinstance(effect, QGraphicsOpacityEffect):
                    effect = QGraphicsOpacityEffect(target)
                    target.setGraphicsEffect(effect)
                effect.setOpacity(op)
            except Exception:
                pass

    # ============================================================
    # MÓDULO 2 — YouTube · Vimeo · TikTok · Instagram · Facebook · X (yt-dlp, isolado do VLC)
    # ============================================================

    def start_yt_download(self):
        try:
            url = self.yt_url.text().strip()
            if not url:
                QMessageBox.information(self, "Download", "Cole um link público: YouTube, Vimeo, TikTok, Instagram, Facebook, X/Twitter, etc.")
                return
            if self._yt_worker and self._yt_worker.isRunning():
                QMessageBox.information(self, "Download", "Já existe um download em andamento.")
                return
            self.yt_progress.setValue(0)
            self.yt_status.setText("Iniciando…")
            self.yt_dl_btn.setEnabled(False)
            self.yt_cancel_btn.setEnabled(True)
            self._yt_worker = YtDownloadWorker(url, downloads_dir(), self)
            self._yt_worker.progress.connect(self._on_yt_progress, Qt.QueuedConnection)
            self._yt_worker.finished_ok.connect(self._on_yt_finished, Qt.QueuedConnection)
            self._yt_worker.failed.connect(self._on_yt_failed, Qt.QueuedConnection)
            self._yt_worker.start()
        except Exception as e:
            self.yt_dl_btn.setEnabled(True)
            self.yt_cancel_btn.setEnabled(False)
            self.yt_status.setText("Erro ao iniciar")
            QMessageBox.warning(self, "Download", str(e))

    def cancel_yt_download(self):
        if self._yt_worker and self._yt_worker.isRunning():
            self._yt_worker.cancel()
            self.yt_status.setText("Cancelando…")

    def _on_yt_progress(self, msg, pct):
        self.yt_status.setText(msg)
        try:
            self.yt_progress.setValue(int(max(0, min(100, pct))))
        except Exception:
            pass

    def _on_yt_finished(self, path):
        """Só adiciona à playlist — PVW/PGM ficam a cargo do operador."""
        try:
            self.yt_dl_btn.setEnabled(True)
            self.yt_cancel_btn.setEnabled(False)
            self.yt_progress.setValue(100)
            nome = Path(path).name
            self.yt_status.setText(f"Na playlist · {nome}")
            if not any(self.yt_list.item(i).data(Qt.UserRole) == path
                       for i in range(self.yt_list.count())):
                item = QListWidgetItem(nome)
                item.setData(Qt.UserRole, path)
                self.yt_list.insertItem(0, item)
            if not any(self.playlist.item(i).data(Qt.UserRole) == path
                       for i in range(self.playlist.count())):
                self._add_playlist_item(path, kind="video")
                self.mark_dirty()
            # seleciona o item na playlist (não manda ao PGM)
            if self.yt_auto_play.isChecked():
                for i in range(self.playlist.count()):
                    it = self.playlist.item(i)
                    if it and it.data(Qt.UserRole) == path:
                        self.playlist.setCurrentRow(i)
                        self.playlist.scrollToItem(it)
                        break
        except Exception as e:
            self.yt_dl_btn.setEnabled(True)
            self.yt_cancel_btn.setEnabled(False)
            self.yt_status.setText("Download OK, falha na playlist")
            QMessageBox.warning(self, "Download", f"Arquivo baixado, mas falhou ao listar:\n{e}\n\n{path}")

    def _add_downloaded_to_playlist_only(self, path):
        """Garante entrada na playlist (sem CUT/TAKE). Não remove da aba Download."""
        if not path or not os.path.isfile(path):
            return
        path = str(path)
        already = False
        try:
            for i in range(self.playlist.count()):
                it = self.playlist.item(i)
                if it and str(it.data(Qt.UserRole) or "") == path:
                    self.playlist.setCurrentRow(i)
                    already = True
                    break
        except Exception:
            pass
        if not already:
            self._add_playlist_item(path, kind="video")
            self.mark_dirty()
            try:
                for i in range(self.playlist.count()):
                    it = self.playlist.item(i)
                    if it and str(it.data(Qt.UserRole) or "") == path:
                        self.playlist.setCurrentRow(i)
                        break
            except Exception:
                pass
        try:
            self.yt_status.setText(f"Na playlist · {Path(path).name}")
        except Exception:
            pass

    def _on_yt_failed(self, err):
        self.yt_dl_btn.setEnabled(True)
        self.yt_cancel_btn.setEnabled(False)
        self.yt_status.setText("Falhou")
        QMessageBox.warning(self, "Download", err)

    def _yt_list_has_path(self, path):
        try:
            path = str(path)
            for i in range(self.yt_list.count()):
                it = self.yt_list.item(i)
                if it and str(it.data(Qt.UserRole) or "") == path:
                    return True
        except Exception:
            pass
        return False


    def refresh_downloads_list_from_disk(self):
        """Carrega arquivos já baixados na pasta para a aba Download."""
        try:
            d = downloads_dir()
            exts = {".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi", ".mp3", ".wav", ".m4a", ".ogg"}
            files = sorted(
                [p for p in d.iterdir() if p.is_file() and p.suffix.lower() in exts],
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            for pth in files[:80]:
                self._register_download_list_item(str(pth))
        except Exception as e:
            print("[refresh downloads]", e)

    def _register_download_list_item(self, path):
        """Mantém o clipe na aba Download para selecionar quando quiser."""
        if not path or not os.path.isfile(path):
            return
        path = str(path)
        if self._yt_list_has_path(path):
            return
        try:
            item = QListWidgetItem(Path(path).name)
            item.setData(Qt.UserRole, path)
            item.setToolTip(path)
            self.yt_list.insertItem(0, item)
        except Exception as e:
            print("[yt list register]", e)

    def open_downloads_folder(self):
        """Abrir pasta de downloads e selecionar clipes → vão à playlist e ficam na aba."""
        d = str(downloads_dir())
        try:
            downloads_dir().mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Selecionar clipes baixados (vão para a playlist)",
            d,
            "Vídeo/Áudio (*.mp4 *.mkv *.webm *.mov *.m4v *.avi *.mp3 *.wav *.m4a *.ogg);;Todos (*.*)",
        )
        if not paths:
            # se cancelou, ainda oferece a pasta no Explorer para quem preferir
            try:
                if sys.platform == "win32":
                    os.startfile(d)
                elif sys.platform == "darwin":
                    os.system(f'open "{d}"')
                else:
                    os.system(f'xdg-open "{d}"')
            except Exception as e:
                QMessageBox.information(self, "Pasta", f"{d}\n\n{e}")
            return
        for path in paths:
            try:
                self._register_download_list_item(path)
                self._add_downloaded_to_playlist_only(path)
            except Exception as e:
                print("[open downloads select]", e)
        try:
            self.yt_status.setText(f"{len(paths)} clipe(s) na playlist · disponíveis na aba Download")
        except Exception:
            pass

    def yt_list_project(self, item):
        """Clique na lista de downloads → envia à playlist (item continua na aba)."""
        if item is None:
            return
        path = item.data(Qt.UserRole)
        if path and os.path.isfile(path):
            self._register_download_list_item(path)
            self._add_downloaded_to_playlist_only(path)

    # ============================================================
    # MÓDULO 3 — CRONÔMETRO / RELÓGIO
    # ============================================================

    def obter_tempo_formatado(self):
        """Tempo principal ou +MM:SS quando em atraso (excedente)."""
        if getattr(self, "crono_expired_active", False) and int(getattr(self, "crono_overtime_sec", 0) or 0) > 0:
            sec = int(self.crono_overtime_sec)
            return f"+{sec // 60:02d}:{sec % 60:02d}"
        sec = max(0, int(self.total_seconds))
        return f"{sec // 60:02d}:{sec % 60:02d}"

    def obter_tempo_excedente_formatado(self):
        sec = max(0, int(getattr(self, "crono_overtime_sec", 0) or 0))
        return f"+{sec // 60:02d}:{sec % 60:02d}"


    def atualizar_texto_cronometro(self):
        if getattr(self, "crono_expired_active", False):
            sec = 0
            self.total_seconds = 0
        else:
            sec = max(0, min(5999, int(self.total_seconds)))
            self.total_seconds = sec
        m, s = divmod(sec, 60)
        try:
            self.dig_min_dez.setText(str(m // 10))
            self.dig_min_uni.setText(str(m % 10))
            self.dig_seg_dez.setText(str(s // 10))
            self.dig_seg_uni.setText(str(s % 10))
            self.lbl_crono_preview.setText(self.obter_tempo_formatado())
            if getattr(self, "crono_expired_active", False):
                self.lbl_crono_preview.setStyleSheet(
                    "color:#FFCC66; font: bold 20px Consolas; background:#3A1010; "
                    "border:1px solid #AA4444; border-radius:6px;"
                )
            else:
                self.lbl_crono_preview.setStyleSheet(
                    "color:#00FFCC; font: bold 20px Consolas; background:#0A0E14; "
                    "border:1px solid #2A4050; border-radius:6px;"
                )
        except Exception:
            pass
        self._update_overtime_label()
        self._refresh_crono_outputs()

    def update_timer(self):
        """1 Hz: regressiva, progressiva ou contagem do atraso após zerar."""
        try:
            self.crono_count_down = bool(self.cb_crono_regressiva.isChecked())
            self.crono_auto_expired = bool(self.cb_crono_expired.isChecked())
        except Exception:
            pass

        if not self.crono_running:
            return

        # Já esgotado: continua contando o atraso (excedente) para o palestrante ver
        if getattr(self, "crono_expired_active", False):
            self.crono_overtime_sec = int(getattr(self, "crono_overtime_sec", 0) or 0) + 1
            self._update_overtime_label()
            self.atualizar_texto_cronometro()
            return

        if self.crono_count_down:
            if self.total_seconds > 0:
                self.total_seconds -= 1
                self.atualizar_texto_cronometro()
                if self.total_seconds <= 0:
                    self.total_seconds = 0
                    if self.crono_auto_expired:
                        self._enter_crono_expired(continue_overtime=True)
                    else:
                        self.crono_running = False
                        self.timer_crono.stop()
                        try:
                            self.btn_crono_play.setStyleSheet("")
                        except Exception:
                            pass
            else:
                if self.crono_auto_expired:
                    self._enter_crono_expired(continue_overtime=True)
                else:
                    self.crono_running = False
                    self.timer_crono.stop()
        else:
            # progressiva
            self.total_seconds = min(5999, int(self.total_seconds) + 1)
            self.atualizar_texto_cronometro()


    def atualizar_relogio_mod(self):
        try:
            self.lbl_relogio_mod.setText(QTime.currentTime().toString("HH:mm:ss"))
        except Exception:
            pass
        self._refresh_crono_outputs()

    def crono_iniciar(self):
        # progressiva pode começar do zero; regressiva precisa de tempo > 0
        try:
            self.crono_count_down = bool(self.cb_crono_regressiva.isChecked())
        except Exception:
            pass
        if self.crono_count_down and self.total_seconds <= 0 and not getattr(self, "crono_expired_active", False):
            try:
                self.lbl_crono_overtime.setText("Defina o tempo antes de iniciar (regressiva em 00:00).")
            except Exception:
                print("[crono] regressiva sem tempo definido")
            return
        # se estava em excedente e der play de novo sem limpar, só segue o atraso
        self.crono_running = True
        if not self.timer_crono.isActive():
            self.timer_crono.start()
        try:
            self.btn_crono_play.setStyleSheet("background:#d83b01; color:white; font-weight:700;")
        except Exception:
            pass


    def crono_pausar(self):
        self.crono_running = False
        self.timer_crono.stop()
        try:
            self.btn_crono_play.setStyleSheet("")
        except Exception:
            pass

    def crono_zerar(self):
        self.crono_running = False
        self.timer_crono.stop()
        self.total_seconds = 0
        self.crono_overtime_sec = 0
        self.crono_expired_active = False
        try:
            self.lbl_crono_overtime.setText("")
        except Exception:
            pass
        self.atualizar_texto_cronometro()
        try:
            self.btn_crono_play.setStyleSheet("")
        except Exception:
            pass

    def _on_crono_mode_flags(self, *_):
        try:
            self.crono_count_down = bool(self.cb_crono_regressiva.isChecked())
            self.crono_auto_expired = bool(self.cb_crono_expired.isChecked())
        except Exception:
            pass

    def _update_overtime_label(self):
        try:
            if getattr(self, "crono_expired_active", False):
                self.lbl_crono_overtime.setText(
                    f"ATRASO {self.obter_tempo_excedente_formatado()}"
                )
            else:
                self.lbl_crono_overtime.setText("")
        except Exception:
            pass

    def _enter_crono_expired(self, continue_overtime=True):
        """TEMPO ESGOTADO + inicia contagem do tempo excedente (atraso)."""
        self.crono_expired_active = True
        self.total_seconds = 0
        if not continue_overtime:
            self.crono_running = False
            self.timer_crono.stop()
            try:
                self.btn_crono_play.setStyleSheet("")
            except Exception:
                pass
        else:
            # mantém o timer rodando para o atraso subir a cada segundo
            self.crono_running = True
            if not self.timer_crono.isActive():
                self.timer_crono.start()
            try:
                self.btn_crono_play.setStyleSheet("background:#8B0000; color:white; font-weight:700;")
            except Exception:
                pass
        self._update_overtime_label()
        self.atualizar_texto_cronometro()

    def force_crono_expired_screen(self):
        self._enter_crono_expired(continue_overtime=True)

    def clear_crono_expired_screen(self):
        self.crono_expired_active = False
        self.crono_overtime_sec = 0
        self.crono_running = False
        try:
            self.timer_crono.stop()
            self.btn_crono_play.setStyleSheet("")
            self.lbl_crono_overtime.setText("")
        except Exception:
            pass
        self.atualizar_texto_cronometro()


    def _sync_crono_flags(self, *_):
        self.saida_mostrar_cron = self.cb_show_cron.isChecked()
        self.saida_mostrar_rel = self.cb_show_rel.isChecked()
        self.overlay_mostrar_cron = self.cb_show_cron.isChecked()
        self.overlay_mostrar_rel = self.cb_show_rel.isChecked()
        self._refresh_crono_outputs()

    def _on_crono_transparent(self, checked):
        if self.crono_output is not None:
            self.crono_output.set_transparent_mode(checked)
            self.crono_output.update()

    def _apply_norm_positions(self):
        """Converte posições 0–1 para base 1920×1080 (saídas dedicadas)."""
        try:
            cx, cy = self.pos_crono_n
            rx, ry = self.pos_rel_n
            self.pos_cronometro = QPoint(int(cx * 1920), int(cy * 1080))
            self.pos_relogio = QPoint(int(rx * 1920), int(ry * 1080))
        except Exception:
            pass
        self._refresh_crono_outputs()

    def _refresh_crono_outputs(self):
        for layer in (
            getattr(self, "pvw_crono_layer", None),
            getattr(self, "pgm_crono_layer", None),
            getattr(self, "telao_crono_layer", None),
        ):
            if layer is None:
                continue
            try:
                if layer.isVisible():
                    parent = layer.parentWidget()
                    if parent is not None:
                        layer.setGeometry(0, 0, parent.width(), parent.height())
                    layer.update()
            except Exception:
                pass
        try:
            if getattr(self, "crono_preview", None) is not None:
                self.crono_preview.update()
        except Exception:
            pass
        try:
            if self.crono_output is not None and self.crono_output.isVisible():
                self.crono_output.update()
        except Exception:
            pass
        for win in list((getattr(self, "janelas_crono_saida", None) or {}).values()):
            try:
                if win is not None and win.isVisible():
                    win.update()
            except Exception:
                pass

    def _fit_layer(self, layer, parent):
        if layer is None or parent is None:
            return
        layer.setGeometry(0, 0, parent.width(), parent.height())
        layer.raise_()
        layer.show()
        layer.update()

    def _on_route_pvw(self, on):
        self.pvw_overlay_crono = bool(on)
        layer = getattr(self, "pvw_crono_layer", None)
        if on and layer is not None:
            # ao projetar: centro + legível
            if self.pos_crono_n == (0.5, 0.38) or True:
                pass
            self._fit_layer(layer, getattr(self, "_pvw_vid", None))
        elif layer is not None:
            layer.hide()

    def _on_route_pgm(self, on):
        self.pgm_overlay_crono = bool(on)
        layer = getattr(self, "pgm_crono_layer", None)
        if on and layer is not None:
            self._fit_layer(layer, getattr(self, "_pgm_vid", None))
        elif layer is not None:
            layer.hide()

    def _on_route_telao(self, on):
        self.telao_overlay_crono = bool(on)
        if on:
            try:
                ow = self.output_window
                if self.telao_crono_layer is None:
                    # camada sobre o central widget do telão
                    host = ow.centralWidget() or ow
                    self.telao_crono_layer = DeckCronoLayer(self, "telao", host)
                if not ow.isVisible():
                    # não força abrir o telão — só prepara; usuário abre FULL
                    pass
                host = ow.centralWidget() or ow
                self._fit_layer(self.telao_crono_layer, host)
            except Exception as e:
                print("[crono] telao layer:", e)
        else:
            if self.telao_crono_layer is not None:
                self.telao_crono_layer.hide()

    def _on_fonte_crono(self, v):
        self.tam_fonte_crono = int(v)
        self._refresh_crono_outputs()

    def _on_fonte_rel(self, v):
        self.tam_fonte_relogio = int(v)
        self._refresh_crono_outputs()


    def _crono_state_dict(self):
        return {
            "total_seconds": int(self.total_seconds),
            "running": bool(self.crono_running),
            "cor": self.crono_cor,
            "tam_fonte_crono": int(self.tam_fonte_crono),
            "tam_fonte_relogio": int(self.tam_fonte_relogio),
            "pos_crono_n": tuple(self.pos_crono_n),
            "pos_rel_n": tuple(self.pos_rel_n),
            "show_cron": bool(self.overlay_mostrar_cron),
            "show_rel": bool(self.overlay_mostrar_rel),
            "pip": bool(self.cb_crono_pip.isChecked()) if hasattr(self, "cb_crono_pip") else False,
        }

    def enviar_crono_playlist(self):
        """Congela o estado atual e adiciona como mídia na playlist."""
        import uuid
        st = self._crono_state_dict()
        pip = st.get("pip")
        uid = uuid.uuid4().hex[:8]
        path = f"crono://pip/{uid}" if pip else f"crono://full/{uid}"
        self._crono_snapshots[path] = st
        icon = "📌" if pip else "⏱"
        label = f"{icon} Cronômetro {self.obter_tempo_formatado()}"
        if pip:
            label += " [PIP]"
        item = QListWidgetItem(label)
        item.setData(Qt.UserRole, path)
        item.setData(Qt.UserRole + 1, "crono_pip" if pip else "crono")
        self.playlist.addItem(item)
        self.playlist.setCurrentItem(item)
        self.mark_dirty()
        self.trans_state.setText("Cronômetro → playlist")

    def _apply_crono_snapshot(self, path):
        st = (getattr(self, "_crono_snapshots", {}) or {}).get(path)
        if not st:
            return
        self.total_seconds = int(st.get("total_seconds", 0))
        self.crono_cor = st.get("cor", "#00FFCC")
        self.tam_fonte_crono = int(st.get("tam_fonte_crono", 140))
        self.tam_fonte_relogio = int(st.get("tam_fonte_relogio", 80))
        self.pos_crono_n = tuple(st.get("pos_crono_n", (0.5, 0.50)))
        self.pos_rel_n = tuple(st.get("pos_rel_n", (0.5, 0.58)))
        self.overlay_mostrar_cron = bool(st.get("show_cron", True))
        self.overlay_mostrar_rel = bool(st.get("show_rel", True))
        self.saida_mostrar_cron = self.overlay_mostrar_cron
        self.saida_mostrar_rel = self.overlay_mostrar_rel
        self.atualizar_texto_cronometro()
        if st.get("running"):
            self.crono_iniciar()

    def _render_crono_pixmap(self, transparent=False, w=1920, h=1080):
        from PySide6.QtGui import QImage
        img = QImage(w, h, QImage.Format_ARGB32)
        img.fill(0 if transparent else QColor("#000000").rgba())
        painter = QPainter(img)
        painter.setRenderHint(QPainter.Antialiasing, True)
        cor = QColor(self.crono_cor)
        cx, cy = self.pos_crono_n
        rx, ry = self.pos_rel_n
        if self.overlay_mostrar_cron:
            sz = max(48, int(self.tam_fonte_crono * (h / 1080.0)))
            font = QFont("Consolas", sz, QFont.Bold)
            painter.setFont(font)
            painter.setPen(cor)
            txt = self.obter_tempo_formatado()
            tw = painter.fontMetrics().horizontalAdvance(txt)
            painter.drawText(int(cx * w - tw / 2), int(cy * h), txt)
        if self.overlay_mostrar_rel:
            sz = max(28, int(self.tam_fonte_relogio * (h / 1080.0)))
            font = QFont("Consolas", sz, QFont.Bold)
            painter.setFont(font)
            painter.setPen(cor)
            txt = QTime.currentTime().toString("HH:mm:ss")
            tw = painter.fontMetrics().horizontalAdvance(txt)
            painter.drawText(int(rx * w - tw / 2), int(ry * h), txt)
        painter.end()
        return QPixmap.fromImage(img)

    def _apply_crono_to_deck(self, role, path, pip=False):
        """Aplica snapshot do cronômetro no PVW ou PGM (e TELÃO)."""
        self._apply_crono_snapshot(path)
        if pip:
            # PIP: mantém mídia atual e liga camada transparente
            if role == "pvw":
                self.pvw_overlay_crono = True
                layer = getattr(self, "pvw_crono_layer", None)
                self._fit_layer(layer, getattr(self, "_pvw_vid", None))
                self.pvw_path = path
                self.pvw_kind = "crono_pip"
                self.pvw_file.setText("📌 Cronômetro PIP")
                self.pvw_state.setText("PVW: 📌 PIP")
            else:
                self.pgm_overlay_crono = True
                layer = getattr(self, "pgm_crono_layer", None)
                self._fit_layer(layer, getattr(self, "_pgm_vid", None))
                # também no telão se aberto
                self.telao_overlay_crono = True
                try:
                    self._on_route_telao(True)
                except Exception:
                    pass
            self.update_deck_borders()
            return
        # Full: still preto com texto (substitui mídia)
        pix = self._render_crono_pixmap(transparent=False)
        if role == "pvw":
            try:
                self.pvw.stop()
            except Exception:
                pass
            self.pvw_aspect.show_still(pix)
            self.pvw_overlay_crono = False
            if getattr(self, "pvw_crono_layer", None):
                self.pvw_crono_layer.hide()
            self.pvw_path = path
            self.pvw_kind = "crono"
            self.pvw_file.setText("⏱ Cronômetro")
            self.pvw_state.setText("PVW: ⏱ Cronômetro")
        else:
            try:
                self.pgm.stop()
                self.output.stop()
            except Exception as e:
                print("[cut stop decks]", e)
            self.pgm_aspect.show_still(pix)
            self.output_window.aspect.show_still(pix)
            self.pgm_overlay_crono = False
            if getattr(self, "pgm_crono_layer", None):
                self.pgm_crono_layer.hide()
        self.update_deck_borders()

    def ciclo_cor_crono(self):
        """Clique no botão Cor → próxima cor da lista (rápido, sem painel)."""
        self.crono_color_idx = (getattr(self, "crono_color_idx", 0) + 1) % len(CRONO_COLOR_CYCLE)
        self.crono_cor = CRONO_COLOR_CYCLE[self.crono_color_idx]
        self.btn_crono_cor.setStyleSheet(
            f"background:{self.crono_cor}; color:#000; font-weight:700;"
        )
        for d in (self.dig_min_dez, self.dig_min_uni, self.dig_seg_dez, self.dig_seg_uni):
            d.setStyleSheet(
                f"color:{self.crono_cor}; background:#0A1218; border:2px solid #1A3A40; border-radius:8px;"
            )
        self.lbl_crono_preview.setStyleSheet(
            f"color:{self.crono_cor}; font: bold 22px Consolas; background:#0A0E14; "
            f"border:1px solid #2A4050; border-radius:6px; padding:4px;"
        )
        self._refresh_crono_outputs()

    def centralizar_crono(self):
        """Centro real do quadro 16:9 (cruz do preview)."""
        self.pos_crono_n = (0.5, 0.50)
        self.pos_rel_n = (0.5, 0.68)
        self.tam_fonte_crono = max(self.tam_fonte_crono, 160)
        self.tam_fonte_relogio = max(self.tam_fonte_relogio, 90)
        try:
            self.spin_fonte_crono.blockSignals(True)
            self.spin_fonte_rel.blockSignals(True)
            self.spin_fonte_crono.setValue(self.tam_fonte_crono)
            self.spin_fonte_rel.setValue(self.tam_fonte_relogio)
            self.spin_fonte_crono.blockSignals(False)
            self.spin_fonte_rel.blockSignals(False)
        except Exception:
            pass
        self._apply_norm_positions()

    def crono_toggle_play(self):
        if self.crono_running:
            self.crono_pausar()
        else:
            self.crono_iniciar()

    def _scale_font_for_dest(self, dest_h, base):
        """Fonte proporcional à altura da saída (um pouco maior)."""
        return max(28, int(max(base, dest_h * 0.12)))

    def _crono_target_monitors(self):
        """Lista de índices conforme modo Individual / Conjunto / Replicar todos."""
        screens = QGuiApplication.screens()
        n = len(screens)
        if n == 0:
            return []
        modo = "individual"
        try:
            modo = self.combo_crono_modo.currentData() or "individual"
        except Exception:
            pass
        if modo == "todos":
            # não projeta no monitor do moderador (principal)
            primary = QGuiApplication.primaryScreen()
            out = []
            for i, s in enumerate(screens):
                if s is primary:
                    continue
                out.append(i)
            return out if out else list(range(n))  # se só 1 tela, permite
        if modo == "conjunto":
            idxs = []
            lista = getattr(self, "lista_saida_crono", None)
            if lista is not None:
                for i in range(lista.count()):
                    it = lista.item(i)
                    if it is not None and it.checkState() == Qt.Checked:
                        idxs.append(int(it.data(Qt.UserRole)))
            if idxs:
                return idxs
            modo = "individual"
        # individual
        idx = self.combo_saida_crono.currentData()
        return [0 if idx is None else int(idx)]

    def _on_crono_modo_changed(self, *_):
        modo = self.combo_crono_modo.currentData()
        lista = getattr(self, "lista_saida_crono", None)
        combo = getattr(self, "combo_saida_crono", None)
        if lista is not None:
            lista.setEnabled(modo == "conjunto")
        if combo is not None:
            combo.setEnabled(modo == "individual")

    def toggle_crono_telao(self, on):
        """Desativado — botão TELÃO removido (duplicava projeção)."""
        return

    def projetar_crono_monitores(self):
        """Abre o cronômetro nos monitores (1 ou todos). Sem estado ON/OFF confuso."""
        self._sync_crono_flags()
        if not hasattr(self, "janelas_crono_saida") or self.janelas_crono_saida is None:
            self.janelas_crono_saida = {}
        targets = self._crono_target_monitors()
        if not targets:
            return
        transparent = False
        try:
            transparent = (False if self.cb_crono_transparent is None else self.cb_crono_transparent.isChecked())
        except Exception:
            pass
        active = set()
        for idx in targets:
            win = self.janelas_crono_saida.get(idx)
            if win is None:
                win = CronoOutputWindow(self, idx)
                self.janelas_crono_saida[idx] = win
            win.set_transparent_mode(transparent)
            win.move_to_monitor(int(idx))
            active.add(idx)
        for idx, win in list(self.janelas_crono_saida.items()):
            if idx not in active:
                try:
                    win.hide()
                except Exception:
                    pass
        self._refresh_crono_outputs()

    def toggle_crono_monitor(self, on=True):
        # compat: redireciona
        if on:
            self.projetar_crono_monitores()
        else:
            self.fechar_todas_saidas_crono()

    def toggle_crono_blackout(self, on):
        """Blackout: oculta o cronômetro nas projeções sem fechar as janelas."""
        self._crono_blackout = bool(on)
        for win in list((getattr(self, "janelas_crono_saida", None) or {}).values()):
            try:
                if on:
                    win.hide()
                else:
                    # só reabre se já tinha sido projetado
                    if win is not None:
                        win.show()
                        win.raise_()
            except Exception:
                pass
        try:
            self.btn_crono_fechar.setText("Mostrar" if on else "Blackout")
        except Exception:
            pass
        self._refresh_crono_outputs()

    def fechar_todas_saidas_crono(self):
        """Só oculta as projeções. Mantém tempo, cor, posição e preview do cronômetro."""
        self.telao_overlay_crono = False
        if self.telao_crono_layer is not None:
            try:
                self.telao_crono_layer.hide()
            except Exception:
                pass
        for win in list((getattr(self, "janelas_crono_saida", None) or {}).values()):
            try:
                win.hide()  # não destroy — config permanece
            except Exception:
                pass
        try:
            self.btn_crono_fechar.blockSignals(True)
            self.btn_crono_fechar.setChecked(False)
            self.btn_crono_fechar.setText("Blackout")
            self.btn_crono_fechar.blockSignals(False)
        except Exception:
            pass
        self._crono_blackout = False



    # ============================================================
    # CÂMERA / CAPTURA (preview Qt → PVW Studio → TAKE → PGM/TELÃO)
    # ============================================================

    def cam_refresh_devices(self):
        self.combo_camera.blockSignals(True)
        self.combo_cam_audio.blockSignals(True)
        self.combo_camera.clear()
        self.combo_cam_audio.clear()
        self.combo_cam_audio.addItem("Automático (áudio da placa)", "__auto__")
        if not QT_MM_OK or QMediaDevices is None:
            self.combo_camera.addItem("(sem QtMultimedia)", None)
            self.combo_camera.blockSignals(False)
            self.combo_cam_audio.blockSignals(False)
            return
        try:
            cams = QMediaDevices.videoInputs()
            for d in cams:
                name = d.description() or "Câmera"
                self.combo_camera.addItem(name, d)
            if not cams:
                self.combo_camera.addItem("(nenhuma câmera)", None)
            for a in QMediaDevices.audioInputs():
                self.combo_cam_audio.addItem(a.description() or "Áudio", a)
        except Exception as e:
            print("[cam] devices:", e)
        self.combo_camera.blockSignals(False)
        self.combo_cam_audio.blockSignals(False)
        self._cam_auto_pick_audio()

    def _cam_normalize_name(self, s):
        s = (s or "").lower()
        for ch in ("-", "_", "(", ")", "[", "]", ",", ".", ":"):
            s = s.replace(ch, " ")
        return " ".join(s.split())

    def _cam_auto_pick_audio(self):
        """Escolhe o áudio mais próximo do nome da placa/câmera (modo Automático)."""
        if not hasattr(self, "combo_cam_audio"):
            return
        vname = self._cam_normalize_name(self.combo_camera.currentText())
        if not vname or vname.startswith("("):
            self.combo_cam_audio.setCurrentIndex(0)  # Automático
            return
        # tokens relevantes da placa
        tokens = [t for t in vname.split() if len(t) > 2 and t not in (
            "usb", "video", "camera", "webcam", "hd", "cam", "device", "virtual"
        )]
        best_i, best_score = 0, 0
        for i in range(self.combo_cam_audio.count()):
            data = self.combo_cam_audio.itemData(i)
            if data == "__auto__" or data == "" or data is None and i == 0:
                continue
            aname = self._cam_normalize_name(self.combo_cam_audio.itemText(i))
            score = 0
            if vname and vname in aname:
                score += 10
            if aname and aname in vname:
                score += 8
            for t in tokens:
                if t in aname:
                    score += 3
            # prioriza nomes típicos de captura
            for k in ("capture", "hdmi", "elgato", "avermedia", "blackmagic", "obsbot",
                      "line", "digital", "microphone array", "stereo mix"):
                if k in aname and any(k in vname or t in aname for t in tokens):
                    score += 2
            if score > best_score:
                best_score, best_i = score, i
        # se achou correspondência boa, seleciona; senão fica em Automático (i=0)
        if best_score >= 3:
            self.combo_cam_audio.setCurrentIndex(best_i)
            try:
                self.lbl_cam_status.setText(
                    f"Áudio auto: {self.combo_cam_audio.currentText()}"
                )
            except Exception:
                pass
        else:
            self.combo_cam_audio.setCurrentIndex(0)

    def _cam_on_video_changed(self, *_):
        """Ao trocar a câmera, re-seleciona áudio automático da placa."""
        cur = self.combo_cam_audio.currentData()
        # só força auto se o usuário está em Automático ou se ainda não escolheu manual
        if cur in ("__auto__", "", None) or self.combo_cam_audio.currentIndex() == 0:
            self._cam_auto_pick_audio()
        else:
            # mesmo em manual, tenta sugerir se nomes batem forte
            self._cam_auto_pick_audio()


    def _cam_pick_still_image(self):
        """Imagem estática como fonte de captura (ideia Cronômetro)."""
        try:
            path, _ = QFileDialog.getOpenFileName(
                self, "Imagem para captura",
                str(Path.home()),
                "Imagens (*.png *.jpg *.jpeg *.bmp *.webp);;Todos (*.*)",
            )
            if not path:
                return
            pm = QPixmap(path)
            if pm.isNull():
                return
            self._cam_still_path = path
            self._cam_still_pixmap = pm
            # mostra no preview de câmera se existir
            try:
                if hasattr(self, "cam_preview_label"):
                    self.cam_preview_label.setPixmap(
                        pm.scaled(self.cam_preview_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    )
            except Exception:
                pass
            # frame para overlay
            try:
                self._cam_last_frame = pm.toImage()
            except Exception:
                pass
            try:
                self._rebuild_cam_compose()
            except Exception:
                pass
        except Exception as e:
            print("[cam image]", e)

    def _cam_clear_still_image(self):
        self._cam_still_path = None
        self._cam_still_pixmap = None
        try:
            self._rebuild_cam_compose()
        except Exception:
            pass

    def _cam_pick_bg_color(self):
        c = QColorDialog.getColor(getattr(self, "_cam_bg_color", QColor("#000000")), self, "Fundo da captura")
        if c.isValid():
            self._cam_bg_color = c
            try:
                self.btn_cam_bg.setStyleSheet(
                    f"QPushButton{{background:{c.name()}; border:1px solid #3A5568; border-radius:4px;}}"
                )
            except Exception:
                pass
            try:
                prev = getattr(self, "cam_preview", None)
                if prev is not None:
                    prev.update()
            except Exception:
                pass
            try:
                self._rebuild_cam_compose()
            except Exception:
                pass

    def _cam_stop(self):
        for attr in ("_camera", "_camera2"):
            try:
                cam = getattr(self, attr, None)
                if cam is not None:
                    cam.stop()
            except Exception:
                pass
        self._camera = None
        self._cam_session = None
        self._cam_sink = None
        self._camera2 = None
        self._cam_session2 = None
        self._cam_sink2 = None
        self._cam_stop_audio_meter()
        self._cam_last_frame = None
        self._cam_last_frame2 = None
        self._cam_compose_img = None
        self._cam_compose_dirty = False
        try:
            if getattr(self, "_cam_compose_timer", None) is not None:
                self._cam_compose_timer.stop()
        except Exception:
            pass
        try:
            self.btn_cam_preview.blockSignals(True)
            self.btn_cam_preview.setChecked(False)
            self.btn_cam_preview.blockSignals(False)
            self.btn_cam_preview.setText("▶ Preview")
            self.lbl_cam_status.setText("Câmera parada")
            if getattr(self, "cam_vu", None):
                self.cam_vu.set_levels(0.0, 0.0)
        except Exception:
            pass

    def cam_toggle_preview(self, on):
        if not on:
            self._cam_stop()
            return
        if not QT_MM_OK or QCamera is None:
            msg_box(self, "warn", "Câmera", "PySide6.QtMultimedia não disponível.\nInstale o suporte multimídia do Qt.")
            self.btn_cam_preview.setChecked(False)
            return
        dev = self.combo_camera.currentData()
        if dev is None:
            self.btn_cam_preview.setChecked(False)
            return
        try:
            try:
                if self._camera is not None:
                    self._camera.stop()
            except Exception:
                pass
            self._camera = QCamera(dev)
            # Escolhe o melhor formato disponível (maior resolução com FPS utilizável)
            try:
                self._cam_apply_best_format(self._camera, dev)
            except Exception as e:
                print("[cam format]", e)
            self._cam_session = QMediaCaptureSession()
            self._cam_session.setCamera(self._camera)
            self._cam_sink = QVideoSink(self)
            self._cam_session.setVideoSink(self._cam_sink)
            try:
                self._cam_sink.videoFrameChanged.disconnect()
            except Exception:
                pass
            self._cam_sink.videoFrameChanged.connect(self._on_cam_frame, Qt.QueuedConnection)
            self._camera.start()
            self._cam_device_id = dev.description() if hasattr(dev, "description") else str(dev)
            # sem captura 2
            self._camera2 = None
            self._cam_session2 = None
            self._cam_sink2 = None
            self._cam_last_frame2 = None
            self.btn_cam_preview.setText("⏹ Parar")
            res_txt = getattr(self, "_cam_res_label", "") or ""
            self.lbl_cam_status.setText(f"Preview: {self._cam_device_id}{res_txt}")
            self._cam_auto_pick_audio()
            # áudio inicia SEMPRE em mute — usuário desmuta no botão 🔇
            try:
                self._cam_muted = True
                if getattr(self, "btn_cam_mute", None) is not None:
                    self.btn_cam_mute.blockSignals(True)
                    self.btn_cam_mute.setChecked(True)
                    self.btn_cam_mute.setText("🔇")
                    self.btn_cam_mute.blockSignals(False)
            except Exception:
                self._cam_muted = True
            # áudio DEPOIS do vídeo — evita conflito de exclusão na placa
            QTimer.singleShot(500, self._cam_start_audio_meter)
            self.cam_compose_mode = "c1"
            self._cam_shape_changed()
            self._cam_compose_dirty = True
            if not self._cam_compose_timer.isActive():
                self._cam_compose_timer.start()
        except Exception as e:
            try:
                self.lbl_cam_status.setText(f"Erro: {e}")
            except Exception:
                pass
            msg_box(self, "warn", "Câmera 1", f"Não foi possível iniciar a captura:\n{e}")
            self._cam_stop()

    def _cam_apply_best_format(self, camera, device):
        """Seleciona a maior resolução razoável (preferência 1080p/720p @ >=24fps)."""
        self._cam_res_label = ""
        if camera is None or device is None:
            return
        try:
            import importlib
            importlib.import_module("PySide6.QtMultimedia").QCameraFormat
        except Exception:
            pass  # sonda: formato de câmera indisponível nesta versão do Qt
        formats = []
        try:
            formats = list(device.videoFormats() or [])
        except Exception:
            formats = []
        if not formats:
            return
        def score(fmt):
            try:
                r = fmt.resolution()
                w, h = int(r.width()), int(r.height())
            except Exception:
                w = h = 0
            try:
                # min/max frame rate
                fmin = float(fmt.minFrameRate()) if hasattr(fmt, "minFrameRate") else 0.0
                fmax = float(fmt.maxFrameRate()) if hasattr(fmt, "maxFrameRate") else 30.0
            except Exception:
                fmin, fmax = 0.0, 30.0
            fps = fmax if fmax > 0 else fmin
            # prioriza Full HD, depois 720p, evita formatos minúsculos ou >4K sem necessidade
            pixels = w * h
            bonus = 0
            if w >= 1920 and h >= 1080 and fps >= 24:
                bonus = 5000000
            elif w >= 1280 and h >= 720 and fps >= 24:
                bonus = 2000000
            # penaliza FPS muito baixo
            if fps < 15:
                bonus -= 3000000
            return pixels + bonus + int(fps * 1000)

        formats_sorted = sorted(formats, key=score, reverse=True)
        best = formats_sorted[0]
        try:
            camera.setCameraFormat(best)
            r = best.resolution()
            try:
                fps = float(best.maxFrameRate())
            except Exception:
                fps = 0
            self._cam_res_label = f" · {r.width()}x{r.height()}" + (f"@{fps:.0f}" if fps else "")
            print(f"[cam] format: {r.width()}x{r.height()} fps~{fps}")
        except Exception as e:
            print("[cam] setCameraFormat:", e)

    def _cam_compose_changed(self, *_):
        try:
            self.cam_compose_mode = self.combo_cam_compose.currentData() or "c1"
            self._rebuild_cam_compose()
        except Exception:
            pass

    def _cam_shape_changed(self, *_):
        """Aplica formato na hora em preview, monitores e overlay TELÃO."""
        try:
            self.cam_shape = self.combo_cam_shape.currentData() or "full"
            # reprocessa frame atual
            img = getattr(self, "_cam_last_frame", None)
            if img is not None and not img.isNull():
                self._cam_compose_img = self._apply_cam_shape_crop(img, self.cam_shape)
            else:
                self._cam_compose_img = None
            self._cam_compose_dirty = True
            # preview
            prev = getattr(self, "cam_preview", None)
            if prev is not None:
                if self._cam_compose_img is not None:
                    prev.set_frame(self._cam_compose_img)
                prev.update()
            # monitores externos
            wins = getattr(self, "janelas_cam_saida", None) or {}
            for w in list(wins.values()):
                try:
                    if w is not None and w.isVisible():
                        w.update()
                except Exception:
                    pass
            # overlay TELÃO
            ov = getattr(self, "telao_cam_overlay", None)
            if ov is not None:
                try:
                    ov.update()
                except Exception:
                    pass
        except Exception as e:
            print("[cam shape]", e)

    def _cam_layout_changed(self, *_):
        self._cam_layout = "full"

    def _cam_resolve_audio_name(self):
        """Nome do dispositivo de áudio para VLC (auto = melhor match ou embutido)."""
        adata = self.combo_cam_audio.currentData()
        aname = self.combo_cam_audio.currentText() or ""
        if adata not in ("__auto__", "", None) and aname and not aname.startswith("Automático"):
            return aname
        # modo automático: tenta achar áudio casado com o vídeo
        self._cam_auto_pick_audio()
        adata = self.combo_cam_audio.currentData()
        aname = self.combo_cam_audio.currentText() or ""
        if adata not in ("__auto__", "", None) and aname and not aname.startswith("Automático"):
            return aname
        # DirectShow: adev vazio pede o áudio associado à mesma placa (quando existir)
        return ""

    def _cam_vlc_mrl(self):
        """Monta URL de captura para MPV (dshow/v4l2). Nome mantido por compatibilidade."""
        name = self.combo_camera.currentText() or ""
        if not name or name.startswith("("):
            return None, []
        import platform
        opts = []
        if platform.system() == "Windows":
            adev = self._cam_resolve_audio_name()
            if adev:
                mrl = f"av://dshow:video={name}:audio={adev}"
            else:
                mrl = f"av://dshow:video={name}"
        else:
            idx = self.combo_camera.currentIndex()
            mrl = f"av://v4l2:/dev/video{max(0, idx)}"
        return mrl, opts

    def _on_cam_frame(self, frame):
        """Cam1: guarda frame em alta resolução com descarte se UI estiver ocupada."""
        if getattr(self, "_cam1_busy", False):
            return
        # Limita taxa efetiva ~30 fps no pipeline de preview
        now = time.time()
        last = getattr(self, "_cam1_last_ts", 0.0)
        if now - last < 0.028:
            return
        self._cam1_last_ts = now
        self._cam1_busy = True
        try:
            img = frame.toImage()
            if img.isNull():
                return
            # Mantém até Full HD; só reduz se for 4K+ para preservar fluidez
            if img.width() > 1920:
                img = img.scaledToWidth(1920, Qt.FastTransformation)
            self._cam_last_frame = img
            self._cam_compose_dirty = True
            self._cam_scene_dirty = True
        except Exception:
            pass
        finally:
            self._cam1_busy = False

    def _on_cam_frame2(self, frame):
        """Legado — não usado com cam2 independente."""
        pass

    def _on_cam2_frame(self, frame):
        """Cam2: pipeline independente, não bloqueia Cam1."""
        if getattr(self, "_cam2_busy", False):
            return
        self._cam2_skip = getattr(self, "_cam2_skip", 0) + 1
        if self._cam2_skip % 2 != 0:
            return
        self._cam2_busy = True
        try:
            img = frame.toImage()
            if img.isNull():
                return
            if img.width() > 480:
                img = img.scaledToWidth(480, Qt.FastTransformation)
            self._cam2_last_frame = img
            self._cam2_dirty = True
            self._cam_scene_dirty = True
        except Exception:
            pass
        finally:
            self._cam2_busy = False

    def _cam_compose_tick(self):
        """Atualiza previews e cena a ~20 fps — UI livre entre ticks."""
        try:
            # Cam1 preview
            if getattr(self, "_cam_compose_dirty", False):
                self._cam_compose_dirty = False
                img = self._cam_last_frame
                if img is not None and not img.isNull():
                    shape = getattr(self, "cam_shape", "full") or "full"
                    if shape != "full":
                        img = self._apply_cam_shape_crop(img, shape)
                    self._cam_compose_img = img
                    prev = getattr(self, "cam_preview", None)
                    if prev is not None:
                        prev.set_frame(img)
                        prev.update()
                vu = getattr(self, "cam_vu", None)
                if vu is not None:
                    g = 0.0 if getattr(self, "_cam_muted", False) else float(getattr(self, "_cam_in_gain", 0.8))
                    lvl = float(getattr(self, "_cam_audio_level", 0.0)) * g
                    vu.set_levels(lvl, lvl)
            # Cam2 preview (independente)
            if getattr(self, "_cam2_dirty", False):
                self._cam2_dirty = False
                img2 = self._cam2_last_frame
                if img2 is not None and not img2.isNull():
                    shape2 = getattr(self, "cam2_shape", "full") or "full"
                    show = img2
                    if shape2 != "full":
                        show = self._apply_cam_shape_crop(img2, shape2)
                    prev2 = getattr(self, "cam2_preview", None)
                    if prev2 is not None:
                        prev2.set_frame(show)
                        prev2.update()
                vu2 = getattr(self, "cam2_vu", None)
                if vu2 is not None:
                    g2 = 0.0 if getattr(self, "_cam2_muted", False) else float(getattr(self, "_cam2_in_gain", 0.8))
                    lvl2 = float(getattr(self, "_cam2_audio_level", 0.0)) * g2
                    if hasattr(vu2, "set_levels"):
                        vu2.set_levels(lvl2, lvl2)
                    else:
                        vu2.set_level(lvl2)
            # Overlay TELÃO + monitores externos
            if getattr(self, "telao_cam_overlay", None) is not None and (
                getattr(self, "_cam_to_telao", False) or getattr(self, "_cam2_to_telao", False)
            ):
                try:
                    self.telao_cam_overlay.update()
                except Exception:
                    pass
            wins = getattr(self, "janelas_cam_saida", None) or {}
            if wins and (
                getattr(self, "_cam_proj_active", False) or getattr(self, "_cam2_proj_active", False)
            ):
                for w in list(wins.values()):
                    try:
                        if w is not None and w.isVisible():
                            w.update()
                    except Exception:
                        pass
            self._cam_scene_dirty = False
        except Exception:
            pass

    def _apply_cam_shape_crop(self, img, shape):
        """Recorte/formato da captura (usa helper global)."""
        return apply_cam_shape_to_image(img, shape)

    def _rebuild_cam_compose(self):
        """Monta frame composto (c1+c2) para preview / TELÃO / monitor."""
        from PySide6.QtCore import QRect
        mode = "c1"  # somente captura 1
        shape = getattr(self, "cam_shape", "full") or "full"
        f1 = self._apply_cam_shape_crop(self._cam_last_frame, shape)
        f2 = None
        if mode == "c1" or f2 is None or f2.isNull():
            self._cam_compose_img = f1
            return
        if mode == "c2":
            self._cam_compose_img = f2
            return
        if f1 is None or f1.isNull():
            self._cam_compose_img = f2
            return
        # canvas 16:9 (menor = mais fluido nas duas capturas)
        W, H = 960, 540
        canvas = QImage(W, H, QImage.Format_ARGB32)
        canvas.fill(QColor(0, 0, 0))
        p = QPainter(canvas)
        # Fast = mais fluido; Smooth só no TELÃO se precisar depois
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)

        def fit_draw(img, rect):
            if img is None or img.isNull():
                return
            iw, ih = img.width(), img.height()
            if iw < 1 or ih < 1:
                return
            sc = min(rect.width() / iw, rect.height() / ih)
            dw, dh = max(1, int(iw * sc)), max(1, int(ih * sc))
            dx = rect.x() + (rect.width() - dw) // 2
            dy = rect.y() + (rect.height() - dh) // 2
            p.drawImage(QRect(dx, dy, dw, dh), img)

        if mode == "side":
            fit_draw(f1, QRect(0, 0, W // 2, H))
            fit_draw(f2, QRect(W // 2, 0, W // 2, H))
        elif mode == "stack":
            fit_draw(f1, QRect(0, 0, W, H // 2))
            fit_draw(f2, QRect(0, H // 2, W, H // 2))
        elif mode == "pip_tl":
            fit_draw(f1, QRect(0, 0, W, H))
            fit_draw(f2, QRect(20, 20, W // 4, H // 4))
        elif mode == "pip_tr":
            fit_draw(f1, QRect(0, 0, W, H))
            fit_draw(f2, QRect(W - W // 4 - 20, 20, W // 4, H // 4))
        elif mode == "pip_bl":
            fit_draw(f1, QRect(0, 0, W, H))
            fit_draw(f2, QRect(20, H - H // 4 - 20, W // 4, H // 4))
        elif mode == "pip_br":
            fit_draw(f1, QRect(0, 0, W, H))
            fit_draw(f2, QRect(W - W // 4 - 20, H - H // 4 - 20, W // 4, H // 4))
        else:
            fit_draw(f1, QRect(0, 0, W, H))
        p.end()
        self._cam_compose_img = canvas

    def _cam_stop_audio_meter(self):
        try:
            io = getattr(self, "_cam_audio_io", None)
            if io is not None:
                try:
                    io.readyRead.disconnect()
                except Exception:
                    pass
        except Exception:
            pass
        try:
            if getattr(self, "_cam_audio_src", None) is not None:
                self._cam_audio_src.stop()
        except Exception as e:
            print("[fader src stop]", e)
        try:
            if getattr(self, "_cam_audio_sink", None) is not None:
                self._cam_audio_sink.stop()
        except Exception:
            pass
        self._cam_audio_src = None
        self._cam_audio_sink = None
        self._cam_audio_io = None
        self._cam_audio_out_io = None
        self._cam_audio_level = 0.0


    def _cam2_stop_audio(self):
        try:
            if getattr(self, "_cam2_audio_src", None):
                self._cam2_audio_src.stop()
        except Exception as e:
            print("[fader src stop]", e)
        try:
            if getattr(self, "_cam2_audio_sink", None):
                self._cam2_audio_sink.stop()
        except Exception:
            pass
        self._cam2_audio_src = None
        self._cam2_audio_sink = None
        self._cam2_audio_io = None
        self._cam2_audio_out_io = None
        self._cam2_audio_level = 0.0

    def _cam2_start_audio(self):
        """Áudio só da Câmera 2 (independente da Cam1)."""
        self._cam2_stop_audio()
        if not QT_MM_OK:
            return
        try:
            from PySide6.QtMultimedia import QAudioSource, QAudioSink, QAudioFormat
            data = self.combo_cam2_audio.currentData()
            device = None if data in (None, "", "__auto__") else data
            if device is None:
                try:
                    device = QMediaDevices.defaultAudioInput()
                except Exception:
                    ins = QMediaDevices.audioInputs()
                    device = ins[0] if ins else None
            if device is None:
                return
            fmt = QAudioFormat()
            fmt.setSampleRate(48000)
            fmt.setChannelCount(1)
            fmt.setSampleFormat(QAudioFormat.Int16)
            gain = float(getattr(self, "_cam2_in_gain", 0.8))
            if getattr(self, "_cam2_muted", False):
                gain = 0.0
            self._cam2_audio_src = QAudioSource(device, fmt, self)
            try:
                self._cam2_audio_src.setVolume(gain)
            except Exception:
                pass
            self._cam2_audio_io = self._cam2_audio_src.start()
            try:
                out_dev = QMediaDevices.defaultAudioOutput()
                self._cam2_audio_sink = QAudioSink(out_dev, fmt, self)
                self._cam2_audio_sink.setVolume(gain)
                self._cam2_audio_out_io = self._cam2_audio_sink.start()
            except Exception as e:
                print("[cam2 audio out]", e)
                self._cam2_audio_sink = None
                self._cam2_audio_out_io = None
            if self._cam2_audio_io is not None:
                self._cam2_audio_io.readyRead.connect(self._cam2_on_audio_ready)
        except Exception as e:
            print("[cam2 audio]", e)
            self._cam2_stop_audio()

    def _cam2_on_audio_ready(self):
        try:
            if not getattr(self, "_cam2_audio_io", None):
                return
            data = bytes(self._cam2_audio_io.readAll())
            if len(data) < 4:
                return
            if getattr(self, "_cam2_audio_out_io", None) and not getattr(self, "_cam2_muted", False):
                try:
                    self._cam2_audio_out_io.write(data)
                except Exception:
                    pass
            self._cam2_au_n = getattr(self, "_cam2_au_n", 0) + 1
            if self._cam2_au_n % 4 != 0:
                return
            import array, math
            nmax = min(len(data), 4096)
            samples = array.array("h")
            samples.frombytes(data[: nmax - (nmax % 2)])
            if not samples:
                return
            n = min(len(samples), 1024)
            acc = sum((samples[i] / 32768.0) ** 2 for i in range(n))
            rms = math.sqrt(acc / max(1, n))
            self._cam2_audio_level = 0.7 * getattr(self, "_cam2_audio_level", 0.0) + 0.3 * min(1.0, rms * 5.0)
        except Exception:
            pass

    def _cam_start_audio_meter(self):
        """Áudio da captura → monitor local + VU. Negocia formato e não derruba o app se falhar."""
        self._cam_stop_audio_meter()
        if not QT_MM_OK:
            return
        try:
            from PySide6.QtMultimedia import QAudioSource, QAudioSink, QAudioFormat
        except Exception as e:
            print("[cam audio] import:", e)
            return
        try:
            device = None
            data = self.combo_cam_audio.currentData()
            if data not in (None, "", "__auto__"):
                device = data
            else:
                # tenta match automático de novo; se falhar, default do sistema
                try:
                    self._cam_auto_pick_audio()
                    data = self.combo_cam_audio.currentData()
                    if data not in (None, "", "__auto__"):
                        device = data
                except Exception:
                    pass
            if device is None:
                try:
                    device = QMediaDevices.defaultAudioInput()
                except Exception:
                    ins = QMediaDevices.audioInputs()
                    device = ins[0] if ins else None
            if device is None:
                print("[cam audio] sem dispositivo de entrada")
                try:
                    self.lbl_cam_status.setText(
                        (self.lbl_cam_status.text() or "") + " · sem áudio"
                    )
                except Exception:
                    pass
                return

            # Negocia formato: preferred → 48k mono int16 → 44.1k → o que o device aceitar
            fmt = None
            candidates = []
            try:
                if hasattr(device, "preferredFormat"):
                    pf = device.preferredFormat()
                    if pf is not None:
                        candidates.append(pf)
            except Exception:
                pass
            for rate, ch in ((48000, 1), (48000, 2), (44100, 1), (44100, 2), (16000, 1)):
                f = QAudioFormat()
                try:
                    f.setSampleRate(rate)
                    f.setChannelCount(ch)
                    f.setSampleFormat(QAudioFormat.Int16)
                    candidates.append(f)
                except Exception:
                    continue
            for f in candidates:
                try:
                    if hasattr(device, "isFormatSupported") and not device.isFormatSupported(f):
                        continue
                except Exception:
                    pass
                fmt = f
                break
            if fmt is None:
                fmt = QAudioFormat()
                fmt.setSampleRate(48000)
                fmt.setChannelCount(1)
                fmt.setSampleFormat(QAudioFormat.Int16)

            gain = max(0.0, min(1.0, float(getattr(self, "_cam_in_gain", 0.8))))
            if getattr(self, "_cam_muted", False):
                gain = 0.0

            self._cam_audio_src = QAudioSource(device, fmt, self)
            try:
                self._cam_audio_src.setVolume(gain)
            except Exception:
                pass
            # buffer um pouco maior reduz underrun/xrun em placas de captura
            try:
                if hasattr(self._cam_audio_src, "setBufferSize"):
                    self._cam_audio_src.setBufferSize(8192)
            except Exception:
                pass
            self._cam_audio_io = self._cam_audio_src.start()
            if self._cam_audio_io is None:
                print("[cam audio] start() retornou None")
                self._cam_stop_audio_meter()
                return

            # Monitor para os alto-falantes do operador (opcional — falha silenciosa)
            try:
                out_dev = QMediaDevices.defaultAudioOutput()
                self._cam_audio_sink = QAudioSink(out_dev, fmt, self)
                try:
                    self._cam_audio_sink.setVolume(gain)
                except Exception:
                    pass
                self._cam_audio_out_io = self._cam_audio_sink.start()
            except Exception as e:
                print("[cam audio] saída:", e)
                self._cam_audio_sink = None
                self._cam_audio_out_io = None

            try:
                self._cam_audio_io.readyRead.disconnect()
            except Exception:
                pass
            self._cam_audio_io.readyRead.connect(self._cam_on_audio_ready)
            try:
                desc = device.description() if hasattr(device, "description") else str(device)
            except Exception:
                desc = "?"
            print("[cam audio] monitor ON:", desc)
            try:
                self.lbl_cam_status.setText(
                    f"Preview: {getattr(self, '_cam_device_id', '')}"
                    f"{getattr(self, '_cam_res_label', '')} · áudio OK"
                )
            except Exception:
                pass
        except Exception as e:
            print("[cam audio monitor]", e)
            self._cam_stop_audio_meter()

    def _cam_on_audio_ready(self):
        try:
            if self._cam_audio_io is None:
                return
            data = bytes(self._cam_audio_io.readAll())
            if len(data) < 4:
                return
            # ouvir (monitor do operador)
            if getattr(self, "_cam_audio_out_io", None) is not None and not getattr(self, "_cam_muted", False):
                try:
                    self._cam_audio_out_io.write(data)
                except Exception:
                    pass
            # VU: processa a cada N callbacks para não competir com vídeo
            self._cam_au_n = getattr(self, "_cam_au_n", 0) + 1
            if self._cam_au_n % 3 != 0:
                return
            import array, math
            nmax = min(len(data), 4096)
            samples = array.array("h")
            samples.frombytes(data[: nmax - (nmax % 2)])
            if not samples:
                return
            n = min(len(samples), 1024)
            acc = 0.0
            for i in range(n):
                v = samples[i] / 32768.0
                acc += v * v
            rms = math.sqrt(acc / max(1, n))
            self._cam_audio_level = 0.65 * getattr(self, "_cam_audio_level", 0.0) + 0.35 * min(1.0, rms * 5.0)
        except Exception:
            pass


    def _paint_cam_on_pvw(self, img):
        """Mostra frame no PVW via still (não altera instance VLC de arquivos em disco)."""
        try:
            from PySide6.QtCore import QRect
            # gera pixmap posicionado/escalado no tamanho do aspect
            aspect = self.pvw_aspect
            w, h = max(1, aspect.width()), max(1, aspect.height())
            pix = QPixmap(w, h)
            pix.fill(QColor(0, 0, 0))
            painter = QPainter(pix)
            painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
            scale = float(getattr(self, "cam_scale", 1.0) or 1.0)
            nx, ny = getattr(self, "cam_pos_n", (0.5, 0.5))
            iw, ih = img.width(), img.height()
            if iw > 0 and ih > 0:
                fit = min(w / iw, h / ih) * scale
                dw, dh = max(1, int(iw * fit)), max(1, int(ih * fit))
                dx = int(nx * w - dw / 2)
                dy = int(ny * h - dh / 2)
                painter.drawImage(QRect(dx, dy, dw, dh), img)
            painter.end()
            aspect.show_still(pix)
        except Exception:
            pass

    def cam_send_to_pvw(self):
        """Envia captura preparada ao PVW (frames Qt, sem mexer no motor de arquivos)."""
        if self._cam_last_frame is None:
            # tenta ligar preview
            if not self.btn_cam_preview.isChecked():
                self.btn_cam_preview.setChecked(True)
            if self._cam_last_frame is None:
                QMessageBox.information(self, "Câmera", "Ligue o Preview antes de enviar ao PVW.")
                return
        self._cam_to_pvw = True
        name = self.combo_camera.currentText() or "Câmera"
        self.pvw_path = f"cam://{name}"
        self.pvw_kind = "camera"
        self.pvw_file.setText(f"📷 {name}")
        self.pvw_state.setText(f"PVW: 📷 {name}")
        self._paint_cam_on_pvw(self._cam_last_frame)
        self.lbl_cam_status.setText(f"No PVW: {name}")
        self.update_deck_borders()


    def _cam_in_vol_changed(self, v):
        try:
            self.lbl_cam_in_vol.setText(f"{int(v)}%")
        except Exception:
            pass
        self._cam_in_gain = max(0.0, min(1.0, v / 100.0))
        g = 0.0 if getattr(self, "_cam_muted", False) else self._cam_in_gain
        try:
            if getattr(self, "_cam_audio_src", None) is not None:
                self._cam_audio_src.setVolume(g)
        except Exception:
            pass
        try:
            if getattr(self, "_cam_audio_sink", None) is not None:
                self._cam_audio_sink.setVolume(g)
        except Exception:
            pass

    def _cam_mute_toggled(self, muted):
        self._cam_muted = bool(muted)
        try:
            self.btn_cam_mute.setText("🔇" if muted else "🔊")
        except Exception:
            pass
        self._cam_in_vol_changed(int(self._cam_in_gain * 100))


    def cam2_refresh_devices(self):
        self.combo_camera_b.blockSignals(True)
        self.combo_cam2_audio.blockSignals(True)
        self.combo_camera_b.clear()
        self.combo_cam2_audio.clear()
        self.combo_cam2_audio.addItem("Automático", "__auto__")
        if not QT_MM_OK or QMediaDevices is None:
            self.combo_camera_b.addItem("(sem QtMultimedia)", None)
            self.combo_camera_b.blockSignals(False)
            self.combo_cam2_audio.blockSignals(False)
            return
        try:
            for d in QMediaDevices.videoInputs():
                self.combo_camera_b.addItem(d.description() or "Câmera", d)
            for a in QMediaDevices.audioInputs():
                self.combo_cam2_audio.addItem(a.description() or "Áudio", a)
        except Exception as e:
            print("[cam2] devices", e)
        self.combo_camera_b.blockSignals(False)
        self.combo_cam2_audio.blockSignals(False)
        # monitores
        try:
            self.combo_cam2_monitor.clear()
            screens = QGuiApplication.screens()
            for i, s in enumerate(screens):
                name = s.name() or f"Monitor {i+1}"
                primary = " [principal]" if s == QGuiApplication.primaryScreen() else ""
                self.combo_cam2_monitor.addItem(f"{i+1}: {name}{primary}", i)
            if len(screens) > 1:
                self.combo_cam2_monitor.setCurrentIndex(1)
        except Exception:
            pass

    def _cam2_shape_changed(self, *_):
        self.cam2_shape = self.combo_cam2_shape.currentData() or "full"
        if getattr(self, "cam2_preview", None):
            self.cam2_preview.update()
        if getattr(self, "telao_cam_overlay", None):
            self.telao_cam_overlay.update()

    def _cam2_vol_changed(self, v):
        self.lbl_cam2_vol.setText(f"{int(v)}%")
        self._cam2_in_gain = max(0.0, min(1.0, v / 100.0))
        g = 0.0 if getattr(self, "_cam2_muted", False) else self._cam2_in_gain
        try:
            if self._cam2_audio_src:
                self._cam2_audio_src.setVolume(g)
            if self._cam2_audio_sink:
                self._cam2_audio_sink.setVolume(g)
        except Exception:
            pass

    def _cam2_mute_toggled(self, muted):
        self._cam2_muted = bool(muted)
        try:
            self.btn_cam2_mute.setText("🔇" if muted else "🔊")
        except Exception:
            pass
        self._cam2_vol_changed(int(self._cam2_in_gain * 100))

    def cam2_toggle_preview(self, on):
        if not on:
            self._cam2_stop()
            return
        if not QT_MM_OK or QCamera is None:
            msg_box(self, "warn", "Câmera 2", "QtMultimedia indisponível.")
            self.btn_cam2_preview.setChecked(False)
            return
        dev = self.combo_camera_b.currentData()
        if dev is None:
            self.btn_cam2_preview.setChecked(False)
            return
        try:
            try:
                if self._camera_b is not None:
                    self._camera_b.stop()
            except Exception:
                pass
            self._camera_b = QCamera(dev)
            self._cam_session_b = QMediaCaptureSession()
            self._cam_session_b.setCamera(self._camera_b)
            self._cam_sink_b = QVideoSink(self)
            self._cam_session_b.setVideoSink(self._cam_sink_b)
            self._cam_sink_b.videoFrameChanged.connect(self._on_cam2_frame, Qt.QueuedConnection)
            self._camera_b.start()
            self.btn_cam2_preview.setText("⏹ Parar")
            self.lbl_cam2_status.setText(f"Preview 2: {dev.description() if hasattr(dev,'description') else ''}")
            QTimer.singleShot(450, self._cam2_start_audio)
            self._cam2_shape_changed()
            self._cam2_dirty = True
            if getattr(self, "_cam_compose_timer", None) is not None and not self._cam_compose_timer.isActive():
                self._cam_compose_timer.start()
        except Exception as e:
            try:
                self.lbl_cam2_status.setText(f"Erro: {e}")
            except Exception:
                pass
            msg_box(self, "warn", "Câmera 2", f"Não foi possível iniciar:\n{e}")
            self._cam2_stop()

    def _cam2_stop(self):
        try:
            if self._camera_b is not None:
                self._camera_b.stop()
        except Exception:
            pass
        self._camera_b = None
        self._cam_session_b = None
        self._cam_sink_b = None
        self._cam2_last_frame = None
        self._cam2_stop_audio()
        try:
            self.btn_cam2_preview.blockSignals(True)
            self.btn_cam2_preview.setChecked(False)
            self.btn_cam2_preview.blockSignals(False)
            self.btn_cam2_preview.setText("▶ Preview")
            self.lbl_cam2_status.setText("Câmera 2 parada")
            if self.cam2_vu:
                self.cam2_vu.set_levels(0.0, 0.0)
        except Exception:
            pass

    def _paint_cam_on_telao(self, img):
        """Atualiza overlay do TELÃO — não mexe no VLC."""
        try:
            if getattr(self, "telao_cam_overlay", None) is None:
                return
            self.telao_cam_overlay.set_frame(img)
            if getattr(self, "_cam_to_telao", False) or getattr(self, "_cam2_to_telao", False):
                self.telao_cam_overlay.sync_to_telao()
                self.telao_cam_overlay.update()
        except Exception:
            pass

    def cam_toggle_telao(self, on):
        """Sobrepõe a captura 1 no TELÃO (overlay; não substitui a mídia VLC)."""
        self._cam_to_telao = bool(on)
        if on:
            if self._cam_last_frame is None:
                if not self.btn_cam_preview.isChecked():
                    self.btn_cam_preview.setChecked(True)
            try:
                ow = self.output_window
                if not ow.isVisible():
                    idx = self.monitor_combo.currentData()
                    if idx is None:
                        idx = 0
                    ow.move_to_screen(int(idx), fullscreen=True)
                if getattr(self, "telao_cam_overlay", None) is None:
                    self.telao_cam_overlay = CamTelaoOverlay(self)
                if self._cam_last_frame is not None:
                    self.telao_cam_overlay.set_frame(self._cam_last_frame)
                self.telao_cam_overlay.sync_to_telao()
                self.telao_cam_overlay.show()
                self.telao_cam_overlay.raise_()
                self.lbl_cam_status.setText("Cam1 SOBRE o TELÃO (overlay)")
            except Exception as e:
                print("[cam telao]", e)
                try:
                    self.btn_cam_to_telao.setChecked(False)
                except Exception:
                    pass
                self._cam_to_telao = False
        else:
            # só esconde overlay se cam2 também não estiver no TELÃO
            if not getattr(self, "_cam2_to_telao", False):
                if getattr(self, "telao_cam_overlay", None) is not None:
                    try:
                        self.telao_cam_overlay.hide()
                    except Exception:
                        pass
            else:
                if getattr(self, "telao_cam_overlay", None) is not None:
                    self.telao_cam_overlay.update()
            self.lbl_cam_status.setText("Overlay TELÃO Cam1 off")

    def cam2_toggle_telao(self, on):
        self._cam2_to_telao = bool(on)
        if on:
            try:
                if self._cam2_last_frame is None and hasattr(self, "btn_cam2_preview") and not self.btn_cam2_preview.isChecked():
                    self.btn_cam2_preview.setChecked(True)
            except Exception:
                pass
            try:
                if not self._ensure_telao_open_for_overlay():
                    raise RuntimeError("TELÃO indisponível")
                if getattr(self, "telao_cam_overlay", None) is None:
                    self.telao_cam_overlay = CamTelaoOverlay(self)
                self.telao_cam_overlay.sync_to_telao()
                self.telao_cam_overlay.show()
                self.telao_cam_overlay.raise_()
                try:
                    self.lbl_cam2_status.setText("Cam2 → TELÃO (overlay)")
                except Exception:
                    pass
            except Exception as e:
                print("[cam2 telao]", e)
                try:
                    if getattr(self, "btn_cam2_to_telao", None) is not None:
                        self.btn_cam2_to_telao.setChecked(False)
                except Exception:
                    pass
                self._cam2_to_telao = False
        else:
            if not getattr(self, "_cam_to_telao", False):
                self._hide_cam_telao_overlay()
            try:
                self.lbl_cam2_status.setText("Cam2 overlay off — slides ok")
            except Exception:
                pass


    def _cam_shared_project(self, source="cam1"):
        """Abre/atualiza cena composta no(s) monitor(es). Cam1 e Cam2 convivem na mesma janela."""
        screens = QGuiApplication.screens()
        if not screens:
            return
        if source == "cam2":
            modo = "individual"
            try:
                modo = self.combo_cam2_modo.currentData() or "individual"
            except Exception:
                pass
            try:
                idx = self.combo_cam2_monitor.currentData()
            except Exception:
                idx = None
        else:
            modo = "individual"
            try:
                modo = self.combo_cam_modo.currentData() or "individual"
            except Exception:
                pass
            try:
                idx = self.combo_cam_monitor.currentData()
            except Exception:
                idx = None
        primary = QGuiApplication.primaryScreen()
        # Projeção da câmera é INDEPENDENTE do Fullscreen / playlist
        if modo == "todos":
            targets = [i for i, s in enumerate(screens) if s is not primary]
            if not targets:
                targets = list(range(len(screens)))
        elif modo == "conjunto":
            targets = []
            lista = getattr(self, "lista_cam_monitores", None)
            if lista is not None:
                for r in range(lista.count()):
                    it = lista.item(r)
                    if it is not None and it.checkState() == Qt.Checked:
                        try:
                            targets.append(int(it.data(Qt.UserRole)))
                        except Exception:
                            pass
            if not targets:
                # fallback: 1 monitor do combo
                if idx is None:
                    idx = 1 if len(screens) > 1 else 0
                targets = [int(idx)]
        else:
            if idx is None:
                idx = 1 if len(screens) > 1 else 0
            targets = [int(idx)]
        if not hasattr(self, "janelas_cam_saida") or self.janelas_cam_saida is None:
            self.janelas_cam_saida = {}
        self._cam_proj_active = False
        self._cam2_proj_active = False
        # flags de cena
        if source == "cam2":
            self._cam2_proj_active = True
            self._cam2_blackout = False
            try:
                self.btn_cam2_blackout.setChecked(False)
            except Exception:
                pass
        else:
            self._cam_proj_active = True
            self._cam_blackout = False
            try:
                self.btn_cam_blackout.setChecked(False)
            except Exception:
                pass
        active = set()
        for i in targets:
            win = self.janelas_cam_saida.get(i)
            if win is None:
                win = CamOutputWindow(self, i)
                self.janelas_cam_saida[i] = win
            win.move_to_monitor(int(i))
            win.update()
            active.add(i)
        # não esconde monitores ainda usados pela outra câmera
        for i, win in list(self.janelas_cam_saida.items()):
            if i not in active:
                # só esconde se nenhuma das duas estiver projetando neste índice
                # (simplificado: mantém se qualquer proj ativa globalmente)
                if not (getattr(self, "_cam_proj_active", False) or getattr(self, "_cam2_proj_active", False)):
                    try:
                        win.hide()
                    except Exception:
                        pass

    def cam2_project_monitors(self):
        if self._cam2_last_frame is None and not self.btn_cam2_preview.isChecked():
            self.btn_cam2_preview.setChecked(True)
        self._cam_shared_project("cam2")
        try:
            self.lbl_cam2_status.setText("Cam2 na cena (monitor)")
        except Exception:
            pass


    def _on_cam_modo_changed(self, *_):
        modo = "individual"
        try:
            modo = self.combo_cam_modo.currentData() or "individual"
        except Exception:
            pass
        try:
            self.combo_cam_monitor.setEnabled(modo == "individual")
        except Exception:
            pass
        try:
            self.lista_cam_monitores.setEnabled(modo == "conjunto")
        except Exception:
            pass

    def cam_project_monitors(self):
        """Projeta captura 1 na cena composta (pode coexistir com Cam2)."""
        if self._cam_last_frame is None and not self.btn_cam_preview.isChecked():
            self.btn_cam_preview.setChecked(True)
        self._cam_shared_project("cam1")
        try:
            self.lbl_cam_status.setText("Cam1 na cena (monitor)")
        except Exception:
            pass


    def cam2_toggle_blackout(self, on):
        """Blackout só da Câmera 2 (cena e overlay)."""
        self._cam2_blackout = bool(on)
        try:
            self.btn_cam2_blackout.setText("Mostrar" if on else "Blackout")
        except Exception:
            pass
        if getattr(self, "telao_cam_overlay", None) is not None:
            try:
                self.telao_cam_overlay.update()
                if on and not getattr(self, "_cam_to_telao", False):
                    # se só cam2 estava no telao, pode esconder
                    if not getattr(self, "_cam_to_telao", False):
                        pass
                self.telao_cam_overlay.sync_to_telao()
            except Exception:
                pass
        for win in list((getattr(self, "janelas_cam_saida", None) or {}).values()):
            try:
                win.update()
                if on and not getattr(self, "_cam_proj_active", False) and not getattr(self, "_cam2_proj_active", False):
                    win.hide()
                elif not on and (getattr(self, "_cam_proj_active", False) or getattr(self, "_cam2_proj_active", False)):
                    win.show()
            except Exception:
                pass
        for win in list((getattr(self, "janelas_cam2_saida", None) or {}).values()):
            try:
                if on:
                    win.hide()
                else:
                    win.show()
            except Exception:
                pass

    def cam_toggle_blackout(self, on):
        self._cam_blackout = bool(on)
        if getattr(self, "telao_cam_overlay", None) is not None:
            try:
                if on:
                    self.telao_cam_overlay.hide()
                elif getattr(self, "_cam_to_telao", False):
                    self.telao_cam_overlay.sync_to_telao()
            except Exception:
                pass
        for win in list((getattr(self, "janelas_cam_saida", None) or {}).values()):
            try:
                if on:
                    win.hide()
                else:
                    win.show()
                    if self._cam_last_frame is not None:
                        win.set_frame(self._cam_last_frame)
            except Exception:
                pass
        try:
            self.btn_cam_blackout.setText("Mostrar" if on else "Blackout")
        except Exception:
            pass


    def cam_panic_reset(self):
        """Botão PÂNICO: desliga à força toda a câmera e libera o studio/TELÃO.

        Não apaga a mídia do PGM. Fecha overlays, projeções, preview e captura
        para o programa voltar a responder quando o Fullscreen travar.
        """
        print("[PÂNICO] reset câmera / libera studio")
        # 1) flags
        self._cam_to_telao = False
        self._cam2_to_telao = False
        self._cam_to_pvw = False
        self._cam_proj_active = False
        self._cam2_proj_active = False
        self._cam_blackout = False
        self._cam2_blackout = False
        self._cam_compose_dirty = False
        self._cam_scene_dirty = False
        # 2) botões (sem reentrar em slots)
        for name in (
            "btn_cam_to_telao", "btn_cam_preview", "btn_cam_blackout",
            "btn_cam2_to_telao", "btn_cam2_preview", "btn_cam2_blackout",
        ):
            btn = getattr(self, name, None)
            if btn is None:
                continue
            try:
                btn.blockSignals(True)
                if hasattr(btn, "setChecked"):
                    btn.setChecked(False)
                btn.blockSignals(False)
            except Exception:
                pass
        try:
            if getattr(self, "btn_cam_blackout", None) is not None:
                self.btn_cam_blackout.setText("Blackout")
        except Exception:
            pass
        # 3) overlay TELÃO
        ov = getattr(self, "telao_cam_overlay", None)
        if ov is not None:
            try:
                ov.hide()
            except Exception:
                pass
            try:
                if hasattr(ov, "_sync") and ov._sync is not None:
                    ov._sync.stop()
            except Exception:
                pass
            try:
                ov.close()
            except Exception:
                pass
            self.telao_cam_overlay = None
        # 4) janelas de projeção cam1/cam2
        for attr in ("janelas_cam_saida", "janelas_cam2_saida"):
            wins = getattr(self, attr, None) or {}
            for idx, win in list(wins.items()):
                try:
                    win.hide()
                    win.close()
                except Exception:
                    pass
            setattr(self, attr, {})
        try:
            self.fechar_todas_saidas_cam()
        except Exception:
            pass
        # 5) parar captura / timers
        try:
            self._cam_stop()
        except Exception:
            pass
        try:
            self._cam2_stop()
        except Exception:
            pass
        try:
            t = getattr(self, "_cam_compose_timer", None)
            if t is not None and t.isActive():
                t.stop()
        except Exception:
            pass
        self._cam_last_frame = None
        self._cam2_last_frame = None
        # 6) liberar TELÃO / studio (sem fechar mídia do PGM)
        try:
            ow = self.output_window
            if ow is not None and ow.isVisible():
                ow.raise_()
                try:
                    ow.activateWindow()
                except Exception:
                    pass
        except Exception:
            pass
        try:
            self.raise_()
            self.activateWindow()
        except Exception:
            pass
        # 7) processar eventos travados
        try:
            QApplication.processEvents()
        except Exception:
            pass
        try:
            self.lbl_cam_status.setText("PÂNICO: câmera desligada — studio liberado")
            self.lbl_cam_status.setStyleSheet("color:#FF6666; font-size:11px; font-weight:700;")
        except Exception:
            pass
        print("[PÂNICO] concluído")

    def fechar_todas_saidas_cam(self):
        """ESC: oculta projeções da captura e overlay do TELÃO; mantém config."""
        self._cam_to_pvw = False
        self._cam_to_telao = False
        self._cam2_to_telao = False
        self._cam_proj_active = False
        self._cam2_proj_active = False
        try:
            if getattr(self, "btn_cam_to_telao", None) is not None:
                self.btn_cam_to_telao.blockSignals(True)
                self.btn_cam_to_telao.setChecked(False)
                self.btn_cam_to_telao.blockSignals(False)
        except Exception:
            pass
        if getattr(self, "telao_cam_overlay", None) is not None:
            try:
                self.telao_cam_overlay.hide()
            except Exception:
                pass
        for win in list((getattr(self, "janelas_cam_saida", None) or {}).values()):
            try:
                win.hide()
            except Exception:
                pass
        try:
            self.btn_cam_blackout.blockSignals(True)
            self.btn_cam_blackout.setChecked(False)
            self.btn_cam_blackout.setText("Blackout")
            self.btn_cam_blackout.blockSignals(False)
        except Exception:
            pass

    def cam_add_to_playlist(self):
        """Opcional: atalho na playlist."""
        name = self.combo_camera.currentText()
        if not name or name.startswith("("):
            return
        path = f"cam://{name}"
        for i in range(self.playlist.count()):
            if self.playlist.item(i).data(Qt.UserRole) == path:
                self.playlist.setCurrentRow(i)
                return
        item = QListWidgetItem(f"📷 {name}")
        item.setData(Qt.UserRole, path)
        item.setData(Qt.UserRole + 1, "camera")
        self.playlist.addItem(item)
        self.playlist.setCurrentItem(item)
        self.mark_dirty()

    # ============================================================
    # PLAYER DE MÚSICA (independente do VLC)
    # ============================================================

    def music_add_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Adicionar músicas", "",
            "Áudio (*.mp3 *.wav *.flac *.ogg *.m4a *.aac *.wma *.opus);;Todos (*.*)",
        )
        for f in files:
            ext = Path(f).suffix.lower()
            if ext not in AUDIO_EXTS and ext:
                continue
            if f in self.playlist_audios:
                continue
            self.playlist_audios.append(f)
            self.music_list.addItem(Path(f).name)
        if self.indice_audio_atual < 0 and self.playlist_audios:
            self.indice_audio_atual = 0
            self.music_list.setCurrentRow(0)
            self._music_update_title()

    def music_remove(self):
        row = self.music_list.currentRow()
        if row < 0:
            return
        self.music_list.takeItem(row)
        if 0 <= row < len(self.playlist_audios):
            self.playlist_audios.pop(row)
        if self.indice_audio_atual >= len(self.playlist_audios):
            self.indice_audio_atual = len(self.playlist_audios) - 1
        self._music_update_title()

    def music_clear(self):
        self.music_stop()
        self.playlist_audios.clear()
        self.music_list.clear()
        self.indice_audio_atual = -1
        self.lbl_music_title.setText("Nenhuma faixa")
        self.lbl_music_time.setText("00:00  /  00:00")

    def music_select_item(self, item):
        row = self.music_list.row(item)
        if row >= 0:
            self.indice_audio_atual = row
            self._music_update_title()

    def music_play_item(self, item):
        row = self.music_list.row(item)
        if row >= 0:
            self.indice_audio_atual = row
            self._music_load_current(play=True)

    def _music_update_title(self):
        if 0 <= self.indice_audio_atual < len(self.playlist_audios):
            path = self.playlist_audios[self.indice_audio_atual]
            self.lbl_music_title.setText(Path(path).name)
            self._music_load_cover(path)
        else:
            self.lbl_music_title.setText("Nenhuma faixa")
            try:
                self.lbl_music_cover.setPixmap(QPixmap())
                self.lbl_music_cover.setText("♪")
            except Exception:
                pass

    def _music_load_cover(self, path):
        """Capa: folder.jpg/cover.jpg na pasta da faixa, se existir."""
        try:
            folder = Path(path).parent
            for name in ("cover.jpg", "cover.png", "folder.jpg", "Folder.jpg", "album.jpg", "front.jpg"):
                c = folder / name
                if c.exists():
                    pm = QPixmap(str(c))
                    if not pm.isNull():
                        self.lbl_music_cover.setPixmap(
                            pm.scaled(96, 96, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                        )
                        self.lbl_music_cover.setText("")
                        return
            self.lbl_music_cover.setPixmap(QPixmap())
            self.lbl_music_cover.setText("♪")
        except Exception:
            pass

    def _music_load_current(self, play=False):
        if not self.player_musica or not QT_MM_OK:
            return
        if not (0 <= self.indice_audio_atual < len(self.playlist_audios)):
            return
        path = self.playlist_audios[self.indice_audio_atual]
        self.music_list.setCurrentRow(self.indice_audio_atual)
        self._music_update_title()
        try:
            self.player_musica.setSource(QUrl.fromLocalFile(path))
            if play:
                self.player_musica.play()
        except Exception as e:
            print("[music load]", e)

    def music_toggle_play(self):
        if not self.player_musica:
            return
        if not self.playlist_audios:
            self.music_add_files()
            if not self.playlist_audios:
                return
        st = self.player_musica.playbackState()
        if st == QMediaPlayer.PlaybackState.PlayingState:
            self.player_musica.pause()
        else:
            if self.player_musica.source().isEmpty() or self.indice_audio_atual < 0:
                self.indice_audio_atual = max(0, self.indice_audio_atual)
                self._music_load_current(play=True)
            else:
                self.player_musica.play()

    def music_stop(self):
        if self.player_musica:
            try:
                self.player_musica.stop()
            except Exception:
                pass
        self.btn_music_play.setText("▶")
        self._music_playing = False

    def music_prev(self):
        if not self.playlist_audios:
            return
        self.indice_audio_atual = (self.indice_audio_atual - 1) % len(self.playlist_audios)
        self._music_load_current(play=True)

    def music_next(self):
        if not self.playlist_audios:
            return
        nxt = (self.indice_audio_atual + 1) % len(self.playlist_audios)
        if getattr(self, "cb_music_crossfade", None) and self.cb_music_crossfade.isChecked() and self._music_playing:
            self._start_music_crossfade(nxt)
        else:
            self.indice_audio_atual = nxt
            self._music_load_current(play=True)

    def _start_music_crossfade(self, target_idx):
        """Fade out atual → troca faixa → fade in."""
        if not self.player_musica or not self.audio_output_musica:
            self.indice_audio_atual = target_idx
            self._music_load_current(play=True)
            return
        ms = 1200
        try:
            ms = int(self.spin_music_fade.value())
        except Exception:
            pass
        self._music_base_vol = max(0.05, float(self.audio_output_musica.volume() or 0.8))
        steps = max(4, ms // 50)
        self._music_fade_steps = steps
        self._music_fade_i = 0
        self._music_fade_dir = -1  # out
        self._music_fade_target_idx = target_idx
        self._music_fade_timer.start()

    def _music_fade_step(self):
        if not self.audio_output_musica:
            self._music_fade_timer.stop()
            return
        self._music_fade_i += 1
        t = self._music_fade_i / max(1, self._music_fade_steps)
        if self._music_fade_dir < 0:
            # fade out
            vol = self._music_base_vol * max(0.0, 1.0 - t)
            self.audio_output_musica.setVolume(vol)
            if self._music_fade_i >= self._music_fade_steps:
                # swap track
                self.indice_audio_atual = int(self._music_fade_target_idx or 0)
                self._music_load_current(play=True)
                self.audio_output_musica.setVolume(0.0)
                self._music_fade_dir = 1
                self._music_fade_i = 0
        else:
            vol = self._music_base_vol * min(1.0, t)
            self.audio_output_musica.setVolume(vol)
            if self._music_fade_i >= self._music_fade_steps:
                self.audio_output_musica.setVolume(self._music_base_vol)
                self._music_fade_timer.stop()

    def music_mute(self, muted):
        if self.audio_output_musica:
            self.audio_output_musica.setMuted(bool(muted))
        self.btn_music_mute.setText("🔇" if muted else "🔊")

    def music_set_volume(self, v):
        if self.audio_output_musica:
            self.audio_output_musica.setVolume(max(0.0, min(1.0, v / 100.0)))
        self.lbl_music_vol.setText(f"{int(v)}%")

    def music_seek_release(self):
        self._music_seek_block = False
        if self.player_musica and self.player_musica.duration() > 0:
            pos = int(self.slider_music.value() / 1000.0 * self.player_musica.duration())
            self.player_musica.setPosition(pos)

    def _music_fmt(self, ms):
        s = max(0, int(ms // 1000))
        return f"{s // 60:02d}:{s % 60:02d}"

    def _music_pos_changed(self, pos):
        if self._music_seek_block or not self.player_musica:
            return
        dur = max(1, self.player_musica.duration())
        self.slider_music.blockSignals(True)
        self.slider_music.setValue(int(pos / dur * 1000))
        self.slider_music.blockSignals(False)
        self.lbl_music_time.setText(f"{self._music_fmt(pos)}  /  {self._music_fmt(dur)}")

    def _music_dur_changed(self, dur):
        self.lbl_music_time.setText(
            f"{self._music_fmt(self.player_musica.position() if self.player_musica else 0)}  /  {self._music_fmt(dur)}"
        )

    def _music_status_changed(self, status):
        if not QT_MM_OK or not self.player_musica:
            return
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            if self.cb_music_loop.isChecked():
                self.player_musica.setPosition(0)
                self.player_musica.play()
            elif self.cb_music_auto.isChecked() and len(self.playlist_audios) > 1:
                self.music_next()
            else:
                self.btn_music_play.setText("▶")
                self._music_playing = False

    def _music_state_changed(self, state):
        if not QT_MM_OK:
            return
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        self._music_playing = playing
        self.btn_music_play.setText("⏸" if playing else "▶")

    def _music_vu_tick(self):
        """VU da música: somente com RMS real (sem envelope fake)."""
        vu = getattr(self, "music_vu", None)
        if vu is None:
            return
        muted = bool(getattr(self, "btn_music_mute", None) and self.btn_music_mute.isChecked())
        if muted or not getattr(self, "_music_playing", False) or not self.player_musica:
            vu.set_levels(0.0, 0.0)
            self._music_vu_env = 0.0
            return
        vol = max(0.0, min(1.0, (self.slider_music_vol.value() / 100.0)))
        rms = float(getattr(self, "_music_rms", 0.0) or 0.0)
        if rms <= 0.001:
            # sem amostras reais de áudio → VU parado (não inventa movimento)
            vu.set_levels(0.0, 0.0)
            self._music_vu_env = 0.0
            return
        target = min(1.0, rms * 4.0 * vol)
        env = float(getattr(self, "_music_vu_env", 0.0) or 0.0)
        if target > env:
            env += (target - env) * 0.45
        else:
            env += (target - env) * 0.12
        self._music_vu_env = env
        vu.set_levels(env, env)

    def _music_setup_level_probe(self):
        """Tenta QAudioBufferOutput (Qt recente) para RMS real da faixa."""
        self._music_rms = 0.0
        self._music_vu_env = 0.0
        if not self.player_musica:
            return
        try:
            from PySide6.QtMultimedia import QAudioBufferOutput, QAudioFormat
            fmt = QAudioFormat()
            fmt.setSampleRate(44100)
            fmt.setChannelCount(2)
            fmt.setSampleFormat(QAudioFormat.Int16)
            out = QAudioBufferOutput(fmt, self)
            self.player_musica.setAudioBufferOutput(out)
            out.audioBufferReceived.connect(self._music_on_audio_buffer)
            self._music_buffer_out = out
            print("[music] VU probe real (QAudioBufferOutput) ON")
        except Exception:
            self._music_buffer_out = None
            # silencioso — fallback envelope no tick
            pass

    def _music_on_audio_buffer(self, buf):
        try:
            if buf is None or not hasattr(buf, "constData"):
                return
            data = bytes(buf.constData())
            if len(data) < 4:
                return
            import array, math
            samples = array.array("h")
            samples.frombytes(data[: len(data) - (len(data) % 2)])
            if not samples:
                return
            n = min(len(samples), 2048)
            acc = 0.0
            for i in range(n):
                v = samples[i] / 32768.0
                acc += v * v
            rms = math.sqrt(acc / max(1, n))
            self._music_rms = 0.6 * float(getattr(self, "_music_rms", 0.0)) + 0.4 * rms
        except Exception:
            pass


    def toggle_pvw_fullscreen(self):
        """Fullscreen isolado do PVW — não mexe no TELÃO, cronômetro nem câmera."""
        self._toggle_deck_popout("pvw")

    def toggle_pgm_fullscreen(self):
        """Fullscreen isolado do PGM — independente das outras saídas."""
        self._toggle_deck_popout("pgm")

    def _toggle_deck_popout(self, role):
        """Abre/fecha janela fullscreen própria do deck (PVW ou PGM).
        Cada uma é independente do botão Fullscreen do TELÃO e das projeções
        de cronômetro/câmera — sem rebind cruzado nem conflito de ESC.
        """
        attr = f"_popout_{role}"
        win = getattr(self, attr, None)
        if win is not None and win.isVisible():
            try:
                win.close()
            except Exception:
                pass
            setattr(self, attr, None)
            # rebind superfície original
            try:
                deck = self.pvw if role == "pvw" else self.pgm
                deck._bind(force=True)
            except Exception:
                pass
            return
        # permite os dois popouts abertos; não fecha o outro — são independentes
        deck = self.pvw if role == "pvw" else self.pgm
        kind = self.pvw_kind if role == "pvw" else self.pgm_kind
        path = self.pvw_path if role == "pvw" else self.pgm_path
        pop = DeckPopoutWindow(self, role=role)
        setattr(self, attr, pop)
        # monitor: usa o do TELÃO se houver, senão o primário
        try:
            idx = self.monitor_combo.currentData()
            if idx is None:
                idx = 0
        except Exception:
            idx = 0
        pop.show_on_monitor(int(idx))
        # v3.0.0: popout desenha a textura do compositor (PGM=mix,
        # PVW=lado B) — o deck não tem janela nativa p/ rebind.
        if getattr(self, "_comp_active", False) and self._comp_widget is not None \
                and kind in (None, "video", "image", "pdf", "slide"):
            try:
                gl = CompTextureWidget(
                    self._comp_widget, "mix" if role == "pgm" else "b", pop)
                pop.video.hide()
                pop.still.hide()
                pop.layout().addWidget(gl)
                gl.show()
                pop.raise_()
                pop.activateWindow()
                return
            except Exception as e:
                print(f"[popout {role} compositor]", e)
        # conteúdo: still ou vídeo (rebind VLC para a superfície do popout)
        try:
            if kind in ("image", "pdf", "slide") and path:
                pix = self._still_pixmap_for(path)
                pop.show_still(pix)
            elif kind == "video" and path:
                pop.show_video_surface()
                try:
                    if hasattr(deck, "set_surface"):
                        deck.set_surface(pop.video, rebind=True)
                    else:
                        deck.surface = pop.video
                        deck._bind(force=True)
                except Exception as e:
                    print(f"[popout {role}] bind:", e)
            elif kind == "camera":
                # espelha frame da câmera se disponível
                img = getattr(self, "_cam_last_frame", None)
                if img is not None and not img.isNull():
                    pop.show_still(QPixmap.fromImage(img))
                else:
                    pop.show_video_surface()
            else:
                pop.show_video_surface()
        except Exception as e:
            print(f"[popout {role}]", e)
        pop.raise_()
        pop.activateWindow()

    def _on_deck_popout_closed(self, role):
        """Restaura hwnd VLC na superfície original ao fechar o popout."""
        attr = f"_popout_{role}"
        setattr(self, attr, None)
        try:
            deck = self.pvw if role == "pvw" else self.pgm
            surface = self.pvw_surface if role == "pvw" else self.pgm_surface
            if hasattr(deck, "set_surface"):
                deck.set_surface(surface, rebind=True)
            else:
                deck.surface = surface
                deck._bind(force=True)
        except Exception as e:
            print(f"[popout restore {role}]", e)

    def _esc_global(self):
        """ESC: fecha projeções auxiliares (inclui se caiu no monitor do moderador).
        Não encerra o Studio nem força sair do maximizado.
        """
        try:
            for role in ("pvw", "pgm"):
                win = getattr(self, f"_popout_{role}", None)
                if win is not None and win.isVisible():
                    try:
                        win.close()
                    except Exception:
                        pass
        except Exception:
            pass
        try:
            self.fechar_todas_saidas_crono()
        except Exception:
            pass
        try:
            self.fechar_todas_saidas_cam()
        except Exception:
            pass
        try:
            self._aviso_close_outputs()
        except Exception:
            pass
        # se o TELÃO de mídia estiver no monitor primário (mesa), fecha — saída de emergência
        try:
            ow = getattr(self, "output_window", None)
            if ow is not None and ow.isVisible():
                primary = QGuiApplication.primaryScreen()
                on_primary = False
                try:
                    if primary and ow.screen() is primary:
                        on_primary = True
                except Exception:
                    pass
                try:
                    if not on_primary and primary:
                        g = ow.geometry()
                        pg = primary.geometry()
                        # centro da janela dentro do primário
                        cx, cy = g.center().x(), g.center().y()
                        if pg.contains(cx, cy):
                            on_primary = True
                except Exception:
                    pass
                if on_primary:
                    try:
                        ow.hide()
                    except Exception:
                        pass
        except Exception as e:
            print("[esc telao]", e)


    def leave_fullscreen(self):
        # Nunca força o app principal a sair de maximizado via este caminho
        for role in ("pvw", "pgm"):
            win = getattr(self, f"_popout_{role}", None)
            if win is not None and win.isVisible():
                try:
                    win.close()
                except Exception:
                    pass

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        urls = list(event.mimeData().urls() or [])
        paths = []
        for url in urls:
            path = url.toLocalFile()
            if path and os.path.isfile(path) and media_kind(path) != "unknown":
                paths.append(path)
        if not paths:
            event.ignore()
            return
        self._import_files_safe(paths)
        event.acceptProposedAction()

    def closeEvent(self, event):
        try:
            self._save_operator_settings()
        except Exception as e:
            print("[close config operador]", e)
        try:
            self._cancel_visual_transition()
        except Exception as e:
            print("[close cancel transition]", e)
        try:
            if getattr(self, "_comp_widget", None) is not None:
                self._comp_widget.shutdown()
            for _gl in (getattr(self, "_pvw_gl", None),
                        getattr(self, "_telao_gl", None)):
                if _gl is not None:
                    _gl.shutdown()
        except Exception as e:
            print("[close compositor]", e)
        # Pergunta se quer salvar o projeto antes de sair
        try:
            has_content = (
                self.playlist.count() > 0
                or bool(getattr(self, "pvw_path", None))
                or bool(getattr(self, "pgm_path", None))
            )
        except Exception:
            has_content = True
        if has_content:
            try:
                box = QMessageBox(self)
                box.setWindowTitle("Sair — A Media Presenter")
                box.setIcon(QMessageBox.Question)
                box.setText("Deseja salvar o projeto atual antes de fechar?")
                box.setInformativeText(
                    "Sim: salva com segurança e encerra.\n"
                    "Não: encerra (mantém autosave de emergência).\n"
                    "Cancelar: volta ao programa."
                )
                btn_yes = box.addButton("Sim, salvar", QMessageBox.AcceptRole)
                box.addButton("Não", QMessageBox.DestructiveRole)
                btn_cancel = box.addButton("Cancelar", QMessageBox.RejectRole)
                box.setDefaultButton(btn_yes)
                box.exec()
                clicked = box.clickedButton()
                if clicked is btn_cancel:
                    event.ignore()
                    return
                if clicked is btn_yes:
                    try:
                        # salva no último caminho ou pede local
                        dest = getattr(self, "_project_path", None)
                        if dest and os.path.isfile(dest):
                            data = self._serializar_projeto()
                            self._write_json_atomic(dest, data)
                            self._dirty = False
                            self._project_path = dest
                        elif not self.save_playlist() and self.playlist.count() > 0:
                            # cancelou o diálogo de salvar: volta ao programa
                            event.ignore()
                            return
                    except Exception as e:
                        print("[close save]", e)
                        try:
                            self._emergency_save(reason="close-save-fail")
                        except Exception:
                            pass
            except Exception as e:
                print("[close prompt]", e)
        try:
            try:
                self._emergency_save(reason="close")
            except Exception:
                pass
            # para workers/threads p/ não fechar com QThread rodando nem órfãos
            try:
                if getattr(self, "_yt_worker", None) is not None and self._yt_worker.isRunning():
                    self._yt_worker.cancel()
                    self._yt_worker.wait(4000)
            except Exception as e:
                print("[close yt]", e)
            try:
                if getattr(self, "_stt_worker", None) is not None:
                    self.stt_stop()
            except Exception as e:
                print("[close stt]", e)
            for _attr in ("_slide_worker", "_ia_worker", "_thumb_worker"):
                try:
                    _w = getattr(self, _attr, None)
                    if _w is not None and hasattr(_w, "isRunning") and _w.isRunning():
                        if hasattr(_w, "stop"):
                            _w.stop()
                        elif hasattr(_w, "cancel"):
                            _w.cancel()
                        _w.wait(2500)
                except Exception as e:
                    print(f"[close {_attr}]", e)
            # fecha popouts independentes
            for role in ("pvw", "pgm"):
                win = getattr(self, f"_popout_{role}", None)
                if win is not None:
                    try:
                        win.close()
                    except Exception:
                        pass
            if self.transition_running:
                self.transition_timer.stop()
            if self.ftb_running:
                self.ftb_timer.stop()
            try:
                self.autosave_timer.stop()
            except Exception:
                pass
            try:
                self.timer.stop()
            except Exception:
                pass
            try:
                worker = getattr(self, "_thumb_worker", None)
                if worker is not None:
                    worker.stop()
                    worker.wait(2000)
            except Exception as e:
                print("[close thumb worker]", e)
            try:
                self._cam_stop()
            except Exception:
                pass
            try:
                self._cam2_stop()
            except Exception:
                pass
            try:
                self.fechar_todas_saidas_crono()
            except Exception:
                pass
            try:
                self.fechar_todas_saidas_cam()
            except Exception:
                pass
            try:
                self.output_window.close()
            except Exception:
                pass
            try:
                eng = getattr(self, "_vu_engine", None)
                if eng is not None:
                    eng.stop()
            except Exception:
                pass
            try:
                self._aviso_close_outputs()
            except Exception:
                pass
            for deck in (getattr(self, "pvw", None), getattr(self, "pgm", None), getattr(self, "output", None)):
                try:
                    if deck is not None:
                        deck.release()
                except Exception:
                    pass
        except Exception as e:
            print("[close]", e)
        event.accept()


def main():
    if "--versao" in sys.argv[1:] or "--version" in sys.argv[1:]:
        print(f"A Media Presenter {APP_VERSION}")
        return
    # High-DPI / monitores variados (notebook, 1080p, 4K) — antes do QApplication
    try:
        import os as _os
        _os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
        _os.environ.setdefault("QT_AUTO_SCREEN_SCALE_FACTOR", "1")
    except Exception:
        pass
    try:
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
    except Exception:
        pass
    # Compositor v3.0.0: contextos OpenGL compartilhados entre
    # PGM/PVW/TELÃO (texturas compartilháveis entre janelas) — tem
    # que ser antes do QApplication. Vsync ligado (swapInterval=1):
    # quem manda no ritmo de apresentação é a tela, como vMix/OBS.
    try:
        QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
    except Exception as e:
        print("[compositor] AA_ShareOpenGLContexts:", e)
    if COMP_GL_OK and QSurfaceFormat is not None:
        try:
            _fmt = QSurfaceFormat()
            # Shaders GLSL 1.10 + render API do libmpv esperam
            # perfil de compatibilidade; explícito p/ o driver
            # não entregar core profile (v3.2.3).
            try:
                _fmt.setProfile(QSurfaceFormat.CompatibilityProfile)
            except Exception:
                pass
            _fmt.setSwapInterval(1)
            _fmt.setDepthBufferSize(0)
            _fmt.setStencilBufferSize(0)
            _fmt.setSamples(0)
            QSurfaceFormat.setDefaultFormat(_fmt)
        except Exception as e:
            print("[compositor] surface format:", e)
    app = QApplication(sys.argv)
    app.setApplicationName("A Media Presenter")
    app.setFont(QFont("Segoe UI", 9))
    _studio_ref = {"w": None}
    try:
        install_crash_guards(lambda: _studio_ref.get("w"))
    except Exception as e:
        print("[crash-guards]", e)
    app.setStyleSheet(
        app.styleSheet()
        + "QMessageBox{background-color:#1A1525;}"
        + "QMessageBox QLabel{color:#F0F0F0;}"
        + "QMessageBox QPushButton{background:#3A2A5A;color:#FFCC66;"
        + "border:1px solid #7B5CBF;border-radius:6px;padding:6px 14px;}"
    )
    try:
        _ico = resource_path("a_media_presenter.ico")
        if _ico.is_file():
            app.setWindowIcon(QIcon(str(_ico)))
    except Exception:
        pass
    try:
        w = StudioWindow()
    except Exception as e:
        try:
            QMessageBox.critical(
                None,
                "A Media Presenter — não abriu",
                f"Erro ao criar a janela:\n{type(e).__name__}: {e}",
            )
        except Exception:
            print("[StudioWindow]", e)
        raise
    _studio_ref["w"] = w
    try:
        _ico2 = resource_path("a_media_presenter.ico")
        if _ico2.is_file():
            w.setWindowIcon(QIcon(str(_ico2)))
    except Exception:
        pass
    w.showMaximized()
    # após maximizar, reaplica proporções (playlist + botões legíveis)
    def _fit_open():
        try:
            w._apply_responsive_layout(force=True)
        except Exception:
            pass
    QTimer.singleShot(80, _fit_open)
    QTimer.singleShot(400, _fit_open)
    if not MPV_OK:
        def _warn_mpv():
            try:
                QMessageBox.warning(w, "A Media Presenter — vídeo (MPV)", _mpv_help_text())
            except Exception:
                pass
        QTimer.singleShot(600, _warn_mpv)
    sys.exit(app.exec())



if __name__ == "__main__":
    if "--versao" in sys.argv[1:] or "--version" in sys.argv[1:]:
        print(f"A Media Presenter {APP_VERSION}")
        sys.exit(0)
    try:
        main()
    except Exception as e:
        try:
            log = Path.home() / "Documents" / "A_Media_Presenter" / "crash_open.txt"
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(f"{type(e).__name__}: {e}\n", encoding="utf-8")
        except Exception:
            pass
        try:
            app = QApplication.instance() or QApplication(sys.argv)
            QMessageBox.critical(None, "A Media Presenter — não abriu", f"{type(e).__name__}: {e}")
        except Exception:
            print("Falha ao abrir:", e)
        sys.exit(1)
