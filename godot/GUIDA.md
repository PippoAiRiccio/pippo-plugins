Godot 4 from the command line (Godot 4.7, C:\Godot\Godot.exe), without the editor (it opens only for the user). Every tool takes
cartella_progetto: the folder that holds project.godot. Paths inside the project are relative to it (scenes/table.tscn),
in the game code they are res:// paths.
- godot_info_progetto(cartella_progetto): name, renderer, every .tscn and .gd of the project. Start here on a project
  you do not know.
- godot_importa(cartella_progetto): imports images, sounds and fonts into .godot/. Run it the first time, and after
  adding or changing assets: without it load("res://assets/...") fails and screenshots come out empty.
- godot_esegui_script(cartella_progetto, script_relativo, argomenti): runs a script that extends SceneTree or
  MainLoop in --headless (no window) and returns stdout, stderr and exit_code. It is the way to run the tests
  (e.g. tests/run_tests.gd, exit_code 0 = all pass). Every "SCRIPT ERROR" (parse or runtime) comes back in
  errori_script with its file and line, and makes esito "errore" even when the exit code is 0. A runtime error stops
  the script before quit(): the tool closes Godot a few seconds later and says so in nota. Prefer this tool to running
  godot from the terminal, where a pipe can hide the exit code.
- godot_screenshot(cartella_progetto, scena_relativa, percorso_png, frame_di_attesa): opens ONE scene in a window
  for a moment, saves what it shows as PNG (default .pippo/screenshot/<scene>.png) and closes it. It is the only way to
  SEE a scene: then look at the PNG with filesystem.guarda_immagine before saying anything about layout, art or text.
  Raise frame_di_attesa for scenes that animate in. Errors of the scene are in 'errori' and 'log'.
- godot_lancia_gioco(cartella_progetto, scene_relativa, headless, in_background, quit_after, termina_pid): runs the
  game or one scene. quit_after=N closes it after N frames (a smoke test: no errors in stdout/stderr); in_background
  returns a PID, stop it with termina_pid=<PID>. A window the user should play with: in_background=True.
  Windows (not headless) run at 30 FPS, one at a time (a new one closes the one opened before) and close by
  themselves after durata_max_s seconds (default 600, 0 = stays open). While Pippo's model is on the graphics card,
  game windows and godot_screenshot open on the integrated GPU, so they do not take its video memory ('scheda' in the
  result says which card Godot used).
- godot_crea_progetto / godot_crea_scena / godot_crea_script: new project, a .tscn from a list of nodes, a .gd file.
  For a project that already exists, write and edit .gd and .tscn files with the filesystem tools (edit_file for
  changes): these tools rewrite the whole file.
- godot_apri_editor(cartella_progetto, scena_relativa): opens the Godot editor for the USER, only when they ask to
  follow the work or work together. It is theirs: never close it. While it is open they can change and save scenes
  and scripts: read a file again before rewriting it, and ask which scenes they are editing (a scene open in the
  editor is saved back by them with Ctrl+S or F5 and overwrites your changes). Your own tests and screenshots keep
  using the tools above. It opens on the integrated GPU while Pippo's model is on the graphics card.
- godot_esporta(cartella_progetto, cartella_destinazione, nome_file, piattaforma): builds the game (needs
  export_presets.cfg and the export templates). godot_version: which Godot runs.

Godot 4 rules that break files when forgotten: .tscn and .tres use res:// paths, never invented uid:// hashes; a node
name is never a GDScript keyword; GDScript 4 syntax (@export, @onready, signal.connect(callable), await, typed
arrays), never Godot 3 (export var, yield, connect("signal", self, "method")). Logic that must be tested headless
lives in classes without Node or UI code (RefCounted / Resource), so the tests can create them without a scene.
