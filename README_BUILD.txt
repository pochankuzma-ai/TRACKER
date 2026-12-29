CRISTA BINGO — Windows EXE build package
=========================================

This package builds the Windows .exe on GitHub's hosted Windows machine.
You do NOT need to install Python on your own computer.

Steps:
1. Sign in to GitHub (create a free account if needed).
2. Create a new empty repository.
3. Upload the contents of this folder to the repository, including the hidden
   .github/workflows/build.yml file.
4. Open the repository's Actions tab.
5. Select "Build CRISTA BINGO for Windows".
6. Click "Run workflow".
7. When the workflow finishes, open its run page and download the artifact
   named "CRISTA-BINGO-Windows".
8. Extract the downloaded artifact. It contains "CRISTA BINGO.exe".

The executable is built on a Windows runner using PyInstaller. The app itself
does not require Python to be installed on the target PC.

Important:
- This package contains the current CRISTA BINGO tracker source.
- On first launch, use "Выбрать папку logs" and select the folder containing
  Minecraft's latest.log.
- The program starts counting only new log messages after it attaches.
