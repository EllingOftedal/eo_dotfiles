;; extends

; Class names at their definition get their own capture so the theme can make them bold.
; Without a semantic-token language server, usages and definitions are both plain @type.
(class_definition
  name: (identifier) @type.definition)

; Annotated assignments directly in a class body are field declarations (dataclass fields).
; The stock query captures them as @variable.member, the same as `self.x` attribute access.
; ALL_CAPS names stay constants. The priority keeps the capture above LSP semantic tokens.
((class_definition
  body: (block
    (expression_statement
      (assignment
        left: (identifier) @variable.member.declaration
        type: (_)))))
  (#lua-match? @variable.member.declaration "^[%l_]")
  (#set! priority 130))

; Keyword-argument names at a call site are usages, not definitions. The stock query gives
; them @variable.parameter, the same as parameters in a signature; this capture sits on top
; so the theme can drop the italic there.
(keyword_argument
  name: (identifier) @variable.parameter.usage)

; `self` and `cls` keep their own look wherever they appear, including as the value of a
; keyword argument (`digest=self._digest`).
((identifier) @variable.builtin
  (#any-of? @variable.builtin "self" "cls")
  (#set! priority 105))

; Builtin exceptions are language-provided names wherever they appear. The stock query
; captures them as @type.builtin, but a call (`raise TypeError("...")`) is also captured as
; @constructor because the name is capitalised, and that capture wins. This one sits above it.
; Calls of builtin types (`str(...)`, `float(...)`) are not listed here: they stay calls.
((call
  function: (identifier) @type.builtin)
  (#any-of? @type.builtin
    "ArithmeticError" "AssertionError" "AttributeError" "BaseException" "BaseExceptionGroup"
    "BlockingIOError" "BrokenPipeError" "BufferError" "BytesWarning" "ChildProcessError"
    "ConnectionAbortedError" "ConnectionError" "ConnectionRefusedError" "ConnectionResetError"
    "DeprecationWarning" "EOFError" "EncodingWarning" "EnvironmentError" "Exception"
    "ExceptionGroup" "FileExistsError" "FileNotFoundError" "FloatingPointError" "FutureWarning"
    "GeneratorExit" "IOError" "ImportError" "ImportWarning" "IndentationError" "IndexError"
    "InterruptedError" "IsADirectoryError" "KeyError" "KeyboardInterrupt" "LookupError"
    "MemoryError" "ModuleNotFoundError" "NameError" "NotADirectoryError" "NotImplementedError"
    "OSError" "OverflowError" "PendingDeprecationWarning" "PermissionError" "ProcessLookupError"
    "PythonFinalizationError" "RecursionError" "ReferenceError" "ResourceWarning" "RuntimeError"
    "RuntimeWarning" "StopAsyncIteration" "StopIteration" "SyntaxError" "SyntaxWarning"
    "SystemError" "SystemExit" "TabError" "TimeoutError" "TypeError" "UnboundLocalError"
    "UnicodeDecodeError" "UnicodeEncodeError" "UnicodeError" "UnicodeTranslateError"
    "UnicodeWarning" "UserWarning" "ValueError" "Warning" "ZeroDivisionError")
  (#set! priority 105))
