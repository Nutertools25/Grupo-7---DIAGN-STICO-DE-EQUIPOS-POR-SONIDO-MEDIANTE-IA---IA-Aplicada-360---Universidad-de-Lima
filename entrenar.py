"""Entrenamiento y evaluación del diagnóstico acústico de un ventilador.
Uso:  python entrenar.py
Salidas: resultados.csv, matriz_confusion.png, modelo.joblib
"""
import glob
import os
import sys
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.metrics import (
    accuracy_score,
    precision_recall_fscore_support,
    confusion_matrix,
    ConfusionMatrixDisplay,
)
from predecir import SR, SEG, cargar_audio, segmentar, caracteristicas

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CLASES = ["normal", "desbalance", "friccion"]


def resolver_carpeta_datos(carpeta=None):
    if carpeta is not None:
        return carpeta
    subcarpeta = os.path.join(BASE_DIR, "datos")
    if os.path.isdir(os.path.join(subcarpeta, CLASES[0])):
        return subcarpeta
    return BASE_DIR


def cargar_datos(carpeta=None):
    raiz = resolver_carpeta_datos(carpeta)
    X, y, grupos = [], [], []
    for clase in CLASES:
        patron = os.path.join(raiz, clase, "*.wav")
        for ruta in sorted(glob.glob(patron)):
            for s in segmentar(cargar_audio(ruta)):
                X.append(caracteristicas(s))
                y.append(clase)
                grupos.append(ruta)                      # grupo = grabación de origen
    return np.array(X), np.array(y), np.array(grupos)


if __name__ == "__main__":
    X, y, grupos = cargar_datos()
    n_grabaciones = len(set(grupos))
    print(f"Segmentos: {len(y)} | Grabaciones: {n_grabaciones}")

    if len(y) == 0:
        sys.exit(
            "No se encontraron archivos .wav en las subcarpetas "
            f"{', '.join(CLASES)}."
        )
    if n_grabaciones < 5:
        sys.exit(
            f"Se encontraron solo {n_grabaciones} grabaciones. "
            "Se necesitan al menos 5 archivos .wav para GroupKFold(n_splits=5)."
        )

    modelos = {
        "Random Forest": make_pipeline(
            StandardScaler(),
            RandomForestClassifier(n_estimators=200, random_state=42),
        ),
        "SVM (RBF)": make_pipeline(
            StandardScaler(),
            SVC(kernel="rbf", C=10, gamma="scale", probability=True, random_state=42),
        ),
    }

    cv = GroupKFold(n_splits=5)          # nunca mezcla segmentos de una misma grabación
    filas, mejor, mejor_f1, mejor_pred = [], None, -1, None

    for nombre, modelo in modelos.items():
        pred = cross_val_predict(modelo, X, y, groups=grupos, cv=cv)
        p, r, f1, _ = precision_recall_fscore_support(
            y, pred, average="macro", zero_division=0
        )
        filas.append({
            "Modelo": nombre,
            "Exactitud": accuracy_score(y, pred),
            "Precisión": p,
            "Sensibilidad": r,
            "F1": f1,
        })
        if f1 > mejor_f1:
            mejor, mejor_f1, mejor_pred = nombre, f1, pred

    tabla = pd.DataFrame(filas).round(3)
    tabla.to_csv(os.path.join(BASE_DIR, "resultados.csv"), index=False)
    print(tabla.to_string(index=False))

    cm = confusion_matrix(y, mejor_pred, labels=CLASES)
    ConfusionMatrixDisplay(cm, display_labels=CLASES).plot(cmap="Blues", colorbar=False)
    plt.title(f"Matriz de confusión – {mejor}")
    plt.tight_layout()
    plt.savefig(os.path.join(BASE_DIR, "matriz_confusion.png"), dpi=200)

    modelos[mejor].fit(X, y)             # modelo final con todos los datos
    joblib.dump(modelos[mejor], os.path.join(BASE_DIR, "modelo.joblib"))
    print("Mejor modelo:", mejor)