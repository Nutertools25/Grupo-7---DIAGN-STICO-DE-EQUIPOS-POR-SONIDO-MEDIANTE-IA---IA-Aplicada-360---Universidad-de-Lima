"""Diagnóstico acústico de ventiladores (uso por consola o importado por app.py).
Uso por consola:  python predecir.py ruta/al/audio.wav
"""
import math
import os
import sys
from collections import Counter
import joblib
import numpy as np
import soundfile as sf
from scipy.fft import dct
from scipy.signal import resample_poly

SR = 22050          # frecuencia de muestreo (Hz)
SEG = 1.0           # duración de cada segmento (s)
N_FFT = 2048
HOP = 512
N_MELS = 128
N_MFCC = 13

_modelo = None
_filtros_mel = {}


def ruta_recurso(nombre):
    """Carga recursos únicamente desde el paquete interno al ejecutarse como .exe."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, nombre)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), nombre)


def _obtener_banco_mel(sr=SR, n_fft=N_FFT, n_mels=N_MELS):
    clave = (sr, n_fft, n_mels)
    if clave not in _filtros_mel:
        hz_a_mel = lambda f: 2595.0 * np.log10(1.0 + f / 700.0)
        mel_a_hz = lambda m: 700.0 * (10.0 ** (m / 2595.0) - 1.0)

        mels = np.linspace(hz_a_mel(0.0), hz_a_mel(sr / 2.0), n_mels + 2)
        hz = mel_a_hz(mels)
        freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)

        filtros = np.zeros((n_mels, len(freqs)), dtype=np.float64)
        for i in range(n_mels):
            izq, centro, der = hz[i], hz[i + 1], hz[i + 2]
            subida = (freqs - izq) / (centro - izq + 1e-12)
            bajada = (der - freqs) / (der - centro + 1e-12)
            filtros[i] = np.maximum(0.0, np.minimum(subida, bajada))
            filtros[i] *= 2.0 / (der - izq + 1e-12)

        _filtros_mel[clave] = (filtros, freqs)
    return _filtros_mel[clave]


def cargar_audio(ruta):
    senal, sr_orig = sf.read(ruta, dtype="float32", always_2d=False)
    if senal.ndim > 1:
        senal = senal.mean(axis=1)
    if senal.size == 0:
        return senal
    if sr_orig != SR:
        g = math.gcd(SR, sr_orig)
        senal = resample_poly(senal, SR // g, sr_orig // g).astype(np.float32)
    return senal / (np.max(np.abs(senal)) + 1e-9)      # normalización de amplitud


def segmentar(senal, sr=SR, seg=SEG):
    n = int(sr * seg)
    return [senal[i:i + n] for i in range(0, len(senal) - n + 1, n)]


def caracteristicas(s, sr=SR):
    """32 características: 13 MFCC (media y desv.) + 3 descriptores (media y desv.)."""
    s = np.asarray(s, dtype=np.float64)
    pad = N_FFT // 2
    modo_pad = "reflect" if len(s) > pad else "constant"
    s_pad = np.pad(s, pad, mode=modo_pad)

    frames = np.lib.stride_tricks.sliding_window_view(s_pad, N_FFT)[::HOP]
    ventana = np.hanning(N_FFT + 1)[:-1]

    # Espectro de magnitud y potencia
    S = np.abs(np.fft.rfft(frames * ventana, axis=1))
    P = S ** 2

    # 13 MFCC
    filtros, freqs = _obtener_banco_mel(sr, N_FFT, N_MELS)
    mel = P @ filtros.T
    log_mel = 10.0 * np.log10(np.maximum(mel, 1e-10))
    mfcc = dct(log_mel, type=2, axis=1, norm="ortho")[:, :N_MFCC]

    # Centroide espectral, RMS y tasa de cruces por cero
    centroid = (S @ freqs) / (S.sum(axis=1) + 1e-12)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    signos = frames >= 0
    zcr = np.mean(signos[:, 1:] != signos[:, :-1], axis=1)

    otros = np.vstack([centroid, rms, zcr])
    return np.concatenate([
        mfcc.mean(axis=0), mfcc.std(axis=0),
        otros.mean(axis=1), otros.std(axis=1),
    ])


def obtener_modelo():
    global _modelo
    if _modelo is None:
        ruta = ruta_recurso("modelo.joblib")
        if not os.path.exists(ruta):
            raise FileNotFoundError(
                "No se encontró 'modelo.joblib'. Ejecuta primero entrenar.py."
            )
        _modelo = joblib.load(ruta)
    return _modelo


def diagnosticar(ruta_audio):
    modelo = obtener_modelo()
    segmentos = segmentar(cargar_audio(ruta_audio))
    if not segmentos:
        raise ValueError("El audio debe durar al menos 1 segundo.")

    X = np.array([caracteristicas(s) for s in segmentos])
    pred = modelo.predict(X)
    conteo = Counter(pred)
    estado, n = conteo.most_common(1)[0]

    return {
        "estado": estado,
        "coinciden": n,
        "total": len(pred),
        "porcentaje": round(100 * n / len(pred), 1),
        "detalle": dict(conteo),
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Uso: python predecir.py audio.wav")
    try:
        res = diagnosticar(sys.argv[1])
        print(f"Estado estimado del ventilador: {res['estado'].upper()}")
        print(
            f"Segmentos que coinciden: {res['coinciden']}/{res['total']} "
            f"({res['porcentaje']:.0f} %)"
        )
    except Exception as e:
        sys.exit(str(e))