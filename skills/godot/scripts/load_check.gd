extends SceneTree

const HARMLESS: PackedStringArray = [
	"using text path instead",
]


class ProblemRecorder:
	extends Logger

	var problems: PackedStringArray = []
	var _mutex := Mutex.new()

	func _log_error(
		function: String,
		file: String,
		line: int,
		code: String,
		rationale: String,
		_editor_notify: bool,
		_error_type: int,
		_script_backtraces: Array[ScriptBacktrace]
	) -> void:
		var message := rationale if not rationale.is_empty() else code
		for harmless in HARMLESS:
			if harmless in message:
				return
		_mutex.lock()
		problems.append("%s (%s:%d %s)" % [message, file, line, function])
		_mutex.unlock()

	func take() -> PackedStringArray:
		_mutex.lock()
		var taken := problems
		problems = []
		_mutex.unlock()
		return taken


func _initialize() -> void:
	var paths := OS.get_cmdline_user_args()
	if paths.is_empty():
		printerr("usage: godot --headless --path . --script load_check.gd -- res://file ...")
		quit(2)
		return
	var recorder := ProblemRecorder.new()
	OS.add_logger(recorder)
	var failures := 0
	for path in paths:
		recorder.take()
		var problems := _check(path)
		problems.append_array(recorder.take())
		if problems.is_empty():
			print("ok ", path)
		else:
			printerr("FAIL ", path, ": ", "; ".join(problems))
			failures += 1
	OS.remove_logger(recorder)
	quit(1 if failures > 0 else 0)


func _check(path: String) -> PackedStringArray:
	var res := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE_DEEP)
	if res == null:
		return ["does not load"]
	if res is PackedScene:
		var root := (res as PackedScene).instantiate()
		if root == null:
			return ["does not instantiate"]
		root.free()
	return []
