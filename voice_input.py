"""Captura o microfone e transcreve fala em português no próprio computador."""

import os
import queue
from pathlib import Path

import numpy as np
import sounddevice as sd
from pywhispercpp.model import Model


PROJECT_DIR = Path(__file__).resolve().parent
VOICE_MODELS_DIR = PROJECT_DIR / "speech-models"
WHISPER_SAMPLE_RATE = 16_000


class VoiceInput:
    """Grava enquanto solicitado e mantém o modelo Whisper pronto para uso."""

    def __init__(self, device_index=None):
        self._chunks = queue.Queue()
        self._stream = None
        self._sample_rate = WHISPER_SAMPLE_RATE
        self._model = None
        self.device_index = device_index

    @staticmethod
    def list_input_devices():
        """Retorna dispositivos que aceitam pelo menos um canal de entrada."""
        return [
            (index, device)
            for index, device in enumerate(sd.query_devices())
            if device["max_input_channels"] > 0
        ]

    @staticmethod
    def test_microphone(device_index, duration=0.8):
        """Captura uma amostra curta e retorna o nível RMS; não grava em arquivo."""
        info = sd.query_devices(device_index, "input")
        sample_rate = int(info["default_samplerate"])
        audio = sd.rec(
            int(sample_rate * duration),
            samplerate=sample_rate,
            channels=1,
            dtype="float32",
            device=device_index,
            blocking=True,
        )
        return float(np.sqrt(np.mean(np.square(audio))))

    def start_recording(self):
        """Abre o microfone padrão e começa a guardar áudio apenas na memória."""
        if self._stream is not None:
            raise RuntimeError("A gravação já está em andamento.")

        input_device = sd.query_devices(self.device_index, "input")
        self._sample_rate = int(input_device["default_samplerate"])
        self._chunks = queue.Queue()
        stream = sd.RawInputStream(
            samplerate=self._sample_rate,
            blocksize=8000,
            channels=1,
            dtype="int16",
            device=self.device_index,
            callback=self._capture_audio,
        )
        try:
            stream.start()
        except Exception:
            stream.close()
            raise
        self._stream = stream

    def _capture_audio(self, audio, _frames, _time_info, _status):
        """O callback de áudio só coloca os bytes numa fila segura entre threads."""
        self._chunks.put(bytes(audio))

    def stop_recording(self):
        """Fecha a gravação e devolve o áudio temporário em memória."""
        if self._stream is not None:
            stream = self._stream
            self._stream = None
            try:
                stream.stop()
            finally:
                stream.close()

        parts = []
        while True:
            try:
                parts.append(self._chunks.get_nowait())
            except queue.Empty:
                break
        return b"".join(parts)

    def transcribe(self, audio_bytes):
        """Converte o áudio para 16 kHz e devolve o texto reconhecido."""
        if not audio_bytes:
            return ""

        audio = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32)
        audio /= 32768.0
        if self._sample_rate != WHISPER_SAMPLE_RATE:
            output_length = max(
                1,
                round(len(audio) * WHISPER_SAMPLE_RATE / self._sample_rate),
            )
            positions = np.linspace(0, len(audio) - 1, output_length)
            audio = np.interp(
                positions,
                np.arange(len(audio)),
                audio,
            ).astype(np.float32)

        if self._model is None:
            self._model = Model(
                model="base",
                models_dir=str(VOICE_MODELS_DIR),
                language="pt",
                no_timestamps=True,
                print_progress=False,
                print_realtime=False,
                # `None` redirection flushes sys.stderr; pythonw.exe sets it to None.
                redirect_whispercpp_logs_to=False,
                n_threads=min(4, os.cpu_count() or 4),
            )

        segments = self._model.transcribe(
            audio,
            language="pt",
            no_timestamps=True,
            print_progress=False,
        )
        return " ".join(segment.text.strip() for segment in segments).strip()
