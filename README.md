# Transcriptor Cono Sur & Andino (AR · BO · PE · PY)

Aplicación de escritorio para Windows (100% autocontenida, sin requerir Python instalado) enfocada en transcripción local en CPU/GPU, identificación de locutores y comprensión de dialectos, voseo, lunfardo y *jopará* de **Argentina, Bolivia, Perú y Paraguay**.

## Instalación fácil (Windows 10 / 11 x64)

1. Ejecuta **`release\TranscriptorConoSur_Setup_v1.1.0.exe`**.
2. No requiere permisos de administrador (se instala en tu perfil de usuario).
3. Marca **Crear un acceso directo en el Escritorio** si lo deseas.
4. Al finalizar, se abre directamente como aplicación de escritorio nativa (sin consola negra).

> **Primera ejecución:** al transcribir tu primer audio, la app descarga automáticamente el modelo Whisper seleccionado (~800 MB para `LatAm Turbo int8`) y los modelos ONNX de diarización (~45 MB). Luego funciona 100% offline.

## Novedades v1.1.0

* **Ajuste automático de hardware:** al abrir la app detecta RAM total y disponible, núcleos de CPU y presencia de GPU NVIDIA CUDA, seleccionando automáticamente el perfil óptimo (*GPU NVIDIA*, *Alto*, *Equilibrado* o *Liviano*), el modelo recomendado, los hilos de CPU/diarización y `beam_size`, además de avisar si eliges un modelo más pesado que tu RAM libre.
* **Actualizador manual por GitHub Releases:** botón **«Buscar actualizaciones»** en la barra superior (nunca se conecta a internet en segundo plano sin tu permiso). Verifica el último Release de GitHub, descarga el nuevo `Setup.exe`, valida su integridad **SHA-256** e instala la actualización silenciosamente sin borrar tus modelos descargados. También permite actualizar desde un archivo `.exe` local.

## Cómo publicar futuras versiones en GitHub Releases

1. Sube el número de versión en `app/version.py` (ej. `APP_VERSION = "1.2.0"`) y coloca tu repositorio en `DEFAULT_GITHUB_REPO = "tu-usuario/tu-repositorio"`.
2. Ejecuta el compilador automático en PowerShell:
   ```powershell
   cd C:\Users\HP\.gemini\antigravity\scratch\transcriptor-conosur
   .\build_scripts\build_installer.ps1
   ```
3. En tu repositorio de GitHub ve a **Releases → Draft a new release**:
   * **Tag:** `v1.2.0`
   * **Adjunta los 2 archivos** generados en `release\`:
     * `TranscriptorConoSur_Setup_v1.2.0.exe`
     * `TranscriptorConoSur_Setup_v1.2.0.exe.sha256`
4. Cualquier usuario que pulse **«Buscar actualizaciones»** recibirá el aviso, las notas del release y podrá actualizar con un clic.

## Datos y registros del usuario

* Configuración (incluye repositorio GitHub): `%LOCALAPPDATA%\TranscriptorConoSur\settings.json`
* Logs de diagnóstico: `%LOCALAPPDATA%\TranscriptorConoSur\logs\app.log`
* Modelos de diarización: `%LOCALAPPDATA%\TranscriptorConoSur\models\diarization`
* Actualizaciones descargadas: `%LOCALAPPDATA%\TranscriptorConoSur\updates`
* Trabajos temporales (se limpian automáticamente tras 7 días): `%LOCALAPPDATA%\TranscriptorConoSur\workspace_jobs`
