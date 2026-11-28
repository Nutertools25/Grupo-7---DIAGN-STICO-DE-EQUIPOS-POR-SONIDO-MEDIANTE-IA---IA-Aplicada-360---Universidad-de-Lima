Programa de reconocimiento acústico de ventiladores
Versión Desktop: v1.2.0.0

Modo de uso:
1. Abrir los 4 archivos .py en Visual Code Studio
2. Ejecutar: "pip install numpy scipy soundfile scikit-learn joblib pandas matplotlib pillow nuitka zstandard datasets" o
    "pip install numpy", 
    "pip install scipy", 
    "pip install soundfile", 
    "pip install scikit-learn", 
    "pip install joblib", 
    "pip install pandas", 
    "pip install matplotlib", 
    "pip install pillow", 
    "pip install nuitka", 
    "pip install zstandard", 
    "pip install datasets", 
3. Ejecutar: python compliar_exe.py
4. Ejecutar: "python entrenar.py" por primera vez (si se agregan nuevas muestras de audio es necesario volver a ejecutarlo).
5. Se generarán los archivos: modelo.joblib, matriz_confusion.png y resultados.csv, además de otros archivos que son parte del proceso de compilación.
6. Finalizado el proceso, se generará el ejecutable DiagnosticoVentilador.exe
7. Abrir el .exe y cargar una muestra de audio en formato .wav para predecir.

Editado 27/11/2026 21:43
