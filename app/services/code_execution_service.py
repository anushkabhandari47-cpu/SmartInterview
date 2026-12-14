import base64
import json
import os
import shutil
import subprocess
import tempfile
import threading
from typing import Any, Dict, List, Optional, Tuple


SUPPORTED_CODE_LANGUAGES = {"python", "java"}


class CodeExecutionService:
    """
    Executes and evaluates candidate code against scenario test suites.
    Python uses Docker isolation; Java runs locally with time and output limits,
    but without a strong sandbox.
    """

    PYTHON_TIMEOUT_SECONDS = 12.0
    NODE_TIMEOUT_SECONDS = 12.0
    SANDBOX_TIMEOUT_SECONDS = 9.0
    SANDBOX_OUTPUT_LIMIT_BYTES = 65536
    JAVA_OUTPUT_LIMIT_BYTES = 65536
    PYTHON_IMAGE = "python:3.13-slim"
    NODE_IMAGE = "node:20-alpine"
    JAVA_COMPILE_TIMEOUT_SECONDS = 12.0
    JAVA_EXECUTION_TIMEOUT_SECONDS = 6.0

    @classmethod
    def _execute_isolated(cls, code: str, language: str) -> Dict[str, Any]:
        if not shutil.which("docker"):
            return {"error": "Docker is required for isolated code execution.", "results": []}

        if language == "python":
            image = cls.PYTHON_IMAGE
            runner = "python -I -S -"
        else:
            image = cls.NODE_IMAGE
            runner = "node -"

        command = [
            "docker",
            "run",
            "--rm",
            "--pull=never",
            "-i",
            "--network",
            "none",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,nodev,size=16m,uid=65534,gid=65534,mode=700",
            "--user",
            "65534:65534",
            "--memory=128m",
            "--cpus=0.5",
            "--pids-limit=16",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--ulimit",
            "cpu=5:5",
            "--ulimit",
            "fsize=65536:65536",
            "--ulimit",
            "nofile=64:64",
            image,
            "sh",
            "-c",
            f"ulimit -f 128; timeout 6s {runner} > /tmp/candidate-output 2>&1; result=$?; head -c {cls.SANDBOX_OUTPUT_LIMIT_BYTES} /tmp/candidate-output; exit $result",
        ]

        try:
            process = subprocess.run(
                command,
                input=code,
                capture_output=True,
                text=True,
                timeout=cls.SANDBOX_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return {
                "error": f"Execution timed out ({cls.SANDBOX_TIMEOUT_SECONDS}s sandbox limit exceeded).",
                "results": [],
            }
        except Exception as exc:
            return {"error": f"Isolated execution could not start: {exc}", "results": []}

        raw_output = process.stdout.strip()
        if process.returncode in (124, 137, 152):
            return {"error": "Execution timed out (6s sandbox limit exceeded).", "results": []}
        if process.returncode != 0 and not raw_output:
            return {
                "error": process.stderr.strip()[:2000] or f"Sandbox exited with code {process.returncode}.",
                "results": [],
            }

        try:
            lines = [line for line in raw_output.splitlines() if line.strip()]
            return json.loads(lines[-1] if lines else "{}")
        except (json.JSONDecodeError, IndexError):
            return {
                "error": raw_output[:2000] or process.stderr.strip()[:2000] or "Failed to parse sandbox output.",
                "results": [],
            }

    @staticmethod
    def _normalize_comparison(actual: Any, expected: Any) -> bool:
        """Deep comparison handling float tolerance, tuple/list equivalence, and dict equivalence."""
        if actual == expected:
            return True
        if isinstance(actual, float) and isinstance(expected, (int, float)):
            return abs(actual - float(expected)) < 1e-6
        if isinstance(actual, (list, tuple)) and isinstance(expected, (list, tuple)):
            if len(actual) != len(expected):
                return False
            return all(CodeExecutionService._normalize_comparison(a, e) for a, e in zip(actual, expected))
        if isinstance(actual, dict) and isinstance(expected, dict):
            if set(actual.keys()) != set(expected.keys()):
                return False
            return all(CodeExecutionService._normalize_comparison(actual[k], expected[k]) for k in actual)
        return False

    @classmethod
    def execute_python(cls, code: str, entry_point: str, test_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Executes Python code against specified test cases in a subprocess.
        """
        runner_script = f"""
import sys
import io
import json
import time
import traceback

true = True
false = False
null = None

# Raw candidate code
{code}

# Test runner
test_cases_str = {json.dumps(json.dumps(test_cases))}
test_cases = json.loads(test_cases_str)
results = []
entry_fn_name = {json.dumps(entry_point)}

if entry_fn_name not in globals():
    print(json.dumps({{
        "error": "Entry function '" + str(entry_fn_name) + "' was not defined in the code.",
        "results": []
    }}))
    sys.exit(0)

target_fn = globals()[entry_fn_name]

for idx, tc in enumerate(test_cases):
    tc_input = tc.get("input", [])
    expected = tc.get("expected")
    
    stdout_capture = io.StringIO()
    old_stdout = sys.stdout
    sys.stdout = stdout_capture
    
    start_time = time.perf_counter()
    error_msg = None
    actual_res = None
    passed = False
    
    try:
        if isinstance(tc_input, dict):
            actual_res = target_fn(**tc_input)
        elif isinstance(tc_input, list):
            actual_res = target_fn(*tc_input)
        else:
            actual_res = target_fn(tc_input)
            
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        
        # Deep normalization check
        def is_equal(a, e):
            if a == e:
                return True
            if isinstance(a, float) and isinstance(e, (int, float)):
                return abs(a - float(e)) < 1e-6
            if isinstance(a, (list, tuple)) and isinstance(e, (list, tuple)):
                return len(a) == len(e) and all(is_equal(x, y) for x, y in zip(a, e))
            if isinstance(a, dict) and isinstance(e, dict):
                return set(a.keys()) == set(e.keys()) and all(is_equal(a[k], e[k]) for k in a)
            return False

        passed = is_equal(actual_res, expected)
    except Exception as e:
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        error_msg = traceback.format_exc().strip()
    finally:
        sys.stdout = old_stdout
        captured_logs = stdout_capture.getvalue()
        
    results.append({{
        "test_index": idx + 1,
        "name": tc.get("name", "Test Case #" + str(idx + 1)),
        "input": tc_input,
        "expected": expected,
        "actual": actual_res,
        "passed": passed,
        "error": error_msg,
        "stdout": captured_logs,
        "duration_ms": elapsed_ms
    }})

print(json.dumps({{"error": None, "results": results}}))
"""
        return cls._execute_isolated(runner_script, "python")

    @staticmethod
    def _java_type(value: Any) -> str:
        if isinstance(value, bool):
            return "boolean"
        if isinstance(value, int):
            return "int"
        if isinstance(value, float):
            return "double"
        if isinstance(value, str):
            return "String"
        if isinstance(value, dict):
            return "Map<String, Object>"
        if isinstance(value, list):
            element_types = {CodeExecutionService._java_type(item) for item in value if item is not None}
            element_type = next(iter(element_types)) if len(element_types) == 1 else "Object"
            return f"List<{element_type}>"
        return "Object"

    @classmethod
    def build_java_starter_code(
        cls,
        entry_point: str,
        test_cases: List[Dict[str, Any]],
    ) -> str:
        sample = (test_cases or [{}])[0].get("input", [])
        arguments = sample if isinstance(sample, list) else [sample]
        expected = (test_cases or [{}])[0].get("expected")
        return_type = cls._java_type(expected)
        parameters = ", ".join(
            f"{cls._java_type(value)} arg{index}"
            for index, value in enumerate(arguments)
        )
        return (
            "import java.util.*;\n\n"
            "class Solution {\n"
            f"    public static {return_type} {entry_point}({parameters}) {{\n"
            "        throw new UnsupportedOperationException(\"Implement the solution\");\n"
            "    }\n"
            "}\n"
        )

    @classmethod
    def _java_runner_source(
        cls,
        candidate_code: str,
        entry_point: str,
        test_cases: List[Dict[str, Any]],
    ) -> Tuple[str, str]:
        encoded_cases = base64.b64encode(
            json.dumps(test_cases, ensure_ascii=False).encode("utf-8")
        ).decode("ascii")
        harness = r'''
import java.io.*;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.Base64;

public class Main {
    private static final PrintStream REPORT = System.out;
    private static final String ENTRY_POINT = "__ENTRY_POINT__";
    private static final String CASES = "__CASES_BASE64__";

    public static void main(String[] args) {
        try {
            Object parsed = Json.parse(new String(Base64.getDecoder().decode(CASES), StandardCharsets.UTF_8));
            List<?> testCases = (List<?>) parsed;
            Class<?> solution = Class.forName("Solution");
            List<Map<String, Object>> results = new ArrayList<>();
            Method selected = null;
            Object receiver = null;
            for (Object rawCase : testCases) {
                Map<?, ?> testCase = (Map<?, ?>) rawCase;
                Object input = testCase.get("input");
                List<?> inputArgs = input instanceof List ? (List<?>) input : Collections.singletonList(input);
                if (selected == null) {
                    for (Method method : solution.getDeclaredMethods()) {
                        if (method.getName().equals(ENTRY_POINT) && method.getParameterCount() == inputArgs.size()) {
                            selected = method;
                            selected.setAccessible(true);
                            if (!Modifier.isStatic(selected.getModifiers())) receiver = solution.getDeclaredConstructor().newInstance();
                            break;
                        }
                    }
                    if (selected == null) {
                        throw new IllegalArgumentException("Solution must define " + ENTRY_POINT + " with " + inputArgs.size() + " parameter(s).");
                    }
                }

                Object[] invocationArgs = new Object[selected.getParameterCount()];
                Type[] parameterTypes = selected.getGenericParameterTypes();
                for (int i = 0; i < invocationArgs.length; i++) {
                    invocationArgs[i] = convert(inputArgs.get(i), parameterTypes[i]);
                }
                long start = System.nanoTime();
                Object actual = null;
                String error = null;
                boolean passed = false;
                System.setOut(new PrintStream(OutputStream.nullOutputStream()));
                try {
                    actual = selected.invoke(receiver, invocationArgs);
                    passed = equal(actual, testCase.get("expected"));
                } catch (InvocationTargetException exception) {
                    Throwable cause = exception.getCause() == null ? exception : exception.getCause();
                    error = cause.getClass().getSimpleName() + ": " + String.valueOf(cause.getMessage());
                } catch (Throwable exception) {
                    error = exception.getClass().getSimpleName() + ": " + String.valueOf(exception.getMessage());
                } finally {
                    System.setOut(REPORT);
                }

                Map<String, Object> result = new LinkedHashMap<>();
                result.put("test_index", results.size() + 1);
                result.put("name", testCase.containsKey("name")
                    ? testCase.get("name") : "Test Case #" + (results.size() + 1));
                result.put("input", input);
                result.put("expected", testCase.get("expected"));
                result.put("actual", actual);
                result.put("passed", passed);
                result.put("error", error);
                result.put("stdout", "");
                result.put("duration_ms", Math.round((System.nanoTime() - start) / 10000.0) / 100.0);
                results.add(result);
            }
            Map<String, Object> response = new LinkedHashMap<>();
            response.put("error", null);
            response.put("results", results);
            REPORT.println(Json.stringify(response));
        } catch (Throwable exception) {
            Map<String, Object> response = new LinkedHashMap<>();
            response.put("error", exception.getClass().getSimpleName() + ": " + String.valueOf(exception.getMessage()));
            response.put("results", Collections.emptyList());
            REPORT.println(Json.stringify(response));
        }
    }

    private static Object convert(Object value, Type target) {
        if (value == null) return null;
        if (target instanceof ParameterizedType) {
            ParameterizedType parameterized = (ParameterizedType) target;
            Class<?> raw = (Class<?>) parameterized.getRawType();
            Type[] types = parameterized.getActualTypeArguments();
            if (Collection.class.isAssignableFrom(raw) && value instanceof Collection) {
                Collection<Object> converted = Set.class.isAssignableFrom(raw) ? new LinkedHashSet<>() : new ArrayList<>();
                for (Object item : (Collection<?>) value) converted.add(convert(item, types[0]));
                return converted;
            }
            if (Map.class.isAssignableFrom(raw) && value instanceof Map) {
                Map<Object, Object> converted = new LinkedHashMap<>();
                for (Map.Entry<?, ?> item : ((Map<?, ?>) value).entrySet()) {
                    converted.put(convert(item.getKey(), types[0]), convert(item.getValue(), types[1]));
                }
                return converted;
            }
            target = raw;
        }
        if (!(target instanceof Class)) return value;
        Class<?> type = (Class<?>) target;
        if (type.isArray() && value instanceof Collection) {
            Collection<?> items = (Collection<?>) value;
            Object array = Array.newInstance(type.getComponentType(), items.size());
            int index = 0;
            for (Object item : items) Array.set(array, index++, convert(item, type.getComponentType()));
            return array;
        }
        if (value instanceof Number) {
            Number number = (Number) value;
            if (type == int.class || type == Integer.class) return number.intValue();
            if (type == long.class || type == Long.class) return number.longValue();
            if (type == double.class || type == Double.class) return number.doubleValue();
            if (type == float.class || type == Float.class) return number.floatValue();
            if (type == short.class || type == Short.class) return number.shortValue();
            if (type == byte.class || type == Byte.class) return number.byteValue();
        }
        if (type == boolean.class && value instanceof Boolean) return value;
        return value;
    }

    private static boolean equal(Object actual, Object expected) {
        if (actual == expected) return true;
        if (actual == null || expected == null) return false;
        if (actual instanceof Number && expected instanceof Number) {
            return Math.abs(((Number) actual).doubleValue() - ((Number) expected).doubleValue()) < 1e-6;
        }
        if (actual.getClass().isArray() && expected instanceof List) {
            int length = Array.getLength(actual);
            List<?> values = (List<?>) expected;
            if (length != values.size()) return false;
            for (int i = 0; i < length; i++) if (!equal(Array.get(actual, i), values.get(i))) return false;
            return true;
        }
        if (actual instanceof Map && expected instanceof Map) {
            Map<?, ?> left = (Map<?, ?>) actual;
            Map<?, ?> right = (Map<?, ?>) expected;
            if (!left.keySet().equals(right.keySet())) return false;
            for (Object key : left.keySet()) if (!equal(left.get(key), right.get(key))) return false;
            return true;
        }
        if (actual instanceof Iterable && expected instanceof Iterable) {
            Iterator<?> left = ((Iterable<?>) actual).iterator();
            Iterator<?> right = ((Iterable<?>) expected).iterator();
            while (left.hasNext() && right.hasNext()) if (!equal(left.next(), right.next())) return false;
            return !left.hasNext() && !right.hasNext();
        }
        return actual.equals(expected);
    }

    private static final class Json {
        private final String input;
        private int cursor;
        private Json(String input) { this.input = input; }
        static Object parse(String input) { return new Json(input).value(); }
        private void whitespace() { while (cursor < input.length() && Character.isWhitespace(input.charAt(cursor))) cursor++; }
        private Object value() {
            whitespace();
            char current = input.charAt(cursor);
            if (current == '{') return object();
            if (current == '[') return array();
            if (current == '"') return string();
            if (current == 't') { cursor += 4; return Boolean.TRUE; }
            if (current == 'f') { cursor += 5; return Boolean.FALSE; }
            if (current == 'n') { cursor += 4; return null; }
            return number();
        }
        private Map<String, Object> object() {
            Map<String, Object> result = new LinkedHashMap<>(); cursor++;
            whitespace(); if (input.charAt(cursor) == '}') { cursor++; return result; }
            while (true) {
                whitespace(); String key = string(); whitespace(); cursor++;
                result.put(key, value()); whitespace(); char separator = input.charAt(cursor++);
                if (separator == '}') return result;
            }
        }
        private List<Object> array() {
            List<Object> result = new ArrayList<>(); cursor++;
            whitespace(); if (input.charAt(cursor) == ']') { cursor++; return result; }
            while (true) {
                result.add(value()); whitespace(); char separator = input.charAt(cursor++);
                if (separator == ']') return result;
            }
        }
        private String string() {
            StringBuilder result = new StringBuilder(); cursor++;
            while (cursor < input.length()) {
                char current = input.charAt(cursor++);
                if (current == '"') return result.toString();
                if (current != '\\') { result.append(current); continue; }
                char escaped = input.charAt(cursor++);
                if (escaped == 'u') { result.append((char) Integer.parseInt(input.substring(cursor, cursor + 4), 16)); cursor += 4; }
                else if (escaped == 'n') result.append('\n');
                else if (escaped == 'r') result.append('\r');
                else if (escaped == 't') result.append('\t');
                else if (escaped == 'b') result.append('\b');
                else if (escaped == 'f') result.append('\f');
                else result.append(escaped);
            }
            throw new IllegalArgumentException("Unterminated JSON string");
        }
        private Number number() {
            int start = cursor;
            while (cursor < input.length() && "-+0123456789.eE".indexOf(input.charAt(cursor)) >= 0) cursor++;
            String text = input.substring(start, cursor);
            return text.indexOf('.') >= 0 || text.indexOf('e') >= 0 || text.indexOf('E') >= 0
                ? Double.valueOf(text) : Long.valueOf(text);
        }
        static String stringify(Object value) {
            if (value == null) return "null";
            if (value instanceof String || value instanceof Character) return quote(String.valueOf(value));
            if (value instanceof Number || value instanceof Boolean) return String.valueOf(value);
            if (value.getClass().isArray()) {
                List<Object> items = new ArrayList<>();
                for (int i = 0; i < Array.getLength(value); i++) items.add(Array.get(value, i));
                return stringify(items);
            }
            if (value instanceof Map) {
                List<String> pairs = new ArrayList<>();
                for (Map.Entry<?, ?> item : ((Map<?, ?>) value).entrySet()) pairs.add(quote(String.valueOf(item.getKey())) + ":" + stringify(item.getValue()));
                return "{" + String.join(",", pairs) + "}";
            }
            if (value instanceof Iterable) {
                List<String> items = new ArrayList<>();
                for (Object item : (Iterable<?>) value) items.add(stringify(item));
                return "[" + String.join(",", items) + "]";
            }
            return quote(String.valueOf(value));
        }
        private static String quote(String value) {
            StringBuilder result = new StringBuilder("\"");
            for (char current : value.toCharArray()) {
                if (current == '"' || current == '\\') result.append('\\').append(current);
                else if (current == '\n') result.append("\\n");
                else if (current == '\r') result.append("\\r");
                else if (current == '\t') result.append("\\t");
                else if (current < 32) result.append(String.format("\\u%04x", (int) current));
                else result.append(current);
            }
            return result.append('"').toString();
        }
    }
}
'''
        imports, main_class = harness.split("public class Main {", 1)
        return candidate_code, (
            imports
            + "public class Main {"
            + main_class.replace("__ENTRY_POINT__", entry_point)
            .replace("__CASES_BASE64__", encoded_cases)
        )

    @classmethod
    def _run_java_process(cls, command: List[str], cwd: str, timeout: float) -> Tuple[int, str, bool, bool]:
        """Run one Java tool process while bounding wall time and captured output."""
        process = subprocess.Popen(
            command,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0,
        )
        output = bytearray()
        output_limit_exceeded = threading.Event()

        def capture_output() -> None:
            assert process.stdout is not None
            while True:
                block = process.stdout.read(4096)
                if not block:
                    return
                remaining = cls.JAVA_OUTPUT_LIMIT_BYTES - len(output)
                if len(block) > remaining:
                    output.extend(block[:max(remaining, 0)])
                    output_limit_exceeded.set()
                    process.kill()
                    return
                output.extend(block)

        reader = threading.Thread(target=capture_output, daemon=True)
        reader.start()
        timed_out = False
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            process.wait()
        reader.join()
        return (
            process.returncode if process.returncode is not None else -1,
            output.decode("utf-8", errors="replace"),
            timed_out,
            output_limit_exceeded.is_set(),
        )

    @classmethod
    def execute_java(cls, code: str, entry_point: str, test_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
        javac = shutil.which("javac")
        java = shutil.which("java")
        if not javac or not java:
            missing = "javac" if not javac else "java"
            return {
                "error": f"Java execution is unavailable because '{missing}' was not found on PATH. Install a JDK and restart the application.",
                "results": [],
            }
        candidate_source, harness_source = cls._java_runner_source(code, entry_point, test_cases)
        try:
            with tempfile.TemporaryDirectory(prefix="smartinterview-java-") as workdir:
                candidate_path = os.path.join(workdir, "Solution.java")
                harness_path = os.path.join(workdir, "Main.java")
                with open(candidate_path, "w", encoding="utf-8", newline="\n") as candidate_file:
                    candidate_file.write(candidate_source)
                with open(harness_path, "w", encoding="utf-8", newline="\n") as harness_file:
                    harness_file.write(harness_source)

                compile_status, compile_output, timed_out, output_exceeded = cls._run_java_process(
                    [javac, "-J-Xmx128m", "-proc:none", "-encoding", "UTF-8", "-d", workdir, candidate_path, harness_path],
                    workdir,
                    cls.JAVA_COMPILE_TIMEOUT_SECONDS,
                )
                if timed_out:
                    return {"error": "Java compilation timed out.", "results": []}
                if output_exceeded:
                    return {"error": "Java compiler output exceeded the 65536-byte limit.", "results": []}
                if compile_status != 0:
                    return {"error": "Java compilation failed: " + compile_output[-4000:], "results": []}

                run_status, raw_output, timed_out, output_exceeded = cls._run_java_process(
                    [
                        java, "-Xmx128m", "-Xss1m", "-XX:ActiveProcessorCount=1",
                        f"-Djava.io.tmpdir={workdir}", "-cp", workdir, "Main",
                    ],
                    workdir,
                    cls.JAVA_EXECUTION_TIMEOUT_SECONDS,
                )
        except OSError as exc:
            return {"error": f"Java execution could not start: {exc}", "results": []}
        except Exception as exc:
            return {"error": f"Java execution failed: {exc}", "results": []}

        if timed_out:
            return {"error": f"Java execution timed out ({cls.JAVA_EXECUTION_TIMEOUT_SECONDS}s limit exceeded).", "results": []}
        if output_exceeded:
            return {"error": f"Java output exceeded the {cls.JAVA_OUTPUT_LIMIT_BYTES}-byte limit.", "results": []}

        if run_status in (124, 137, 152, -9):
            return {"error": "Java execution timed out or exceeded its process limit.", "results": []}
        raw_output = raw_output.strip()
        if not raw_output and run_status == 0:
            return {"error": "Java program exited before returning judge results.", "results": []}
        if run_status != 0 and not raw_output:
            return {"error": f"Java program exited with code {run_status}.", "results": []}
        try:
            lines = [line for line in raw_output.splitlines() if line.strip()]
            response = json.loads(lines[-1] if lines else "{}")
        except (json.JSONDecodeError, IndexError):
            return {
                "error": raw_output[:2000] or "Failed to parse Java judge output.",
                "results": [],
            }
        if run_status != 0 and not response.get("error"):
            response["error"] = raw_output[-2000:] or f"Java program exited with code {run_status}."
        return response

    @classmethod
    def execute_javascript(cls, code: str, entry_point: str, test_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Executes JavaScript code using Node.js against specified test cases.
        """
        runner_script = f"""
const testCases = {json.dumps(test_cases)};
const entryFnName = {json.dumps(entry_point)};

let capturedLogs = [];
const originalLog = console.log;
console.log = function(...args) {{
  capturedLogs.push(args.map(a => typeof a === 'object' ? JSON.stringify(a) : String(a)).join(' '));
}};

// Candidate user code
{code}

if (typeof global[entryFnName] !== 'function' && typeof eval(entryFnName) !== 'function') {{
  originalLog(JSON.stringify({{
    error: `Entry function '${{entryFnName}}' was not defined in JavaScript code.`,
    results: []
  }}));
  process.exit(0);
}}

const targetFn = typeof global[entryFnName] === 'function' ? global[entryFnName] : eval(entryFnName);

function isEqual(a, e) {{
  if (a === e) return true;
  if (typeof a === 'number' && typeof e === 'number' && Math.abs(a - e) < 1e-6) return true;
  if (Array.isArray(a) && Array.isArray(e)) {{
    if (a.length !== e.length) return false;
    return a.every((val, idx) => isEqual(val, e[idx]));
  }}
  if (typeof a === 'object' && typeof e === 'object' && a !== null && e !== null) {{
    const aKeys = Object.keys(a);
    const eKeys = Object.keys(e);
    if (aKeys.length !== eKeys.length) return false;
    return aKeys.every(k => isEqual(a[k], e[k]));
  }}
  return false;
}}

const results = [];

for (let i = 0; i < testCases.length; i++) {{
  const tc = testCases[i];
  const tcInput = tc.input;
  const expected = tc.expected;
  capturedLogs = [];
  
  const start = process.hrtime.bigint();
  let actual = null;
  let passed = false;
  let errorMsg = null;
  
  try {{
    if (Array.isArray(tcInput)) {{
      actual = targetFn(...tcInput);
    }} else {{
      actual = targetFn(tcInput);
    }}
    passed = isEqual(actual, expected);
  }} catch (err) {{
    errorMsg = err && err.stack ? err.stack : String(err);
  }}
  
  const diffNanos = process.hrtime.bigint() - start;
  const elapsedMs = Math.round(Number(diffNanos) / 1000000 * 100) / 100;
  
  results.push({{
    test_index: i + 1,
    name: tc.name || `Test Case #${{i + 1}}`,
    input: tcInput,
    expected: expected,
    actual: actual,
    passed: passed,
    error: errorMsg,
    stdout: capturedLogs.join('\\n'),
    duration_ms: elapsedMs
  }});
}}

originalLog(JSON.stringify({{ error: null, results: results }}));
"""
        return cls._execute_isolated(runner_script, "javascript")

    @classmethod
    def run_tests(
        cls,
        code: str,
        language: str,
        entry_point: str,
        test_cases: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Unified method to run candidate code against given test cases.
        """
        lang = (language or "python").lower().strip()
        if lang in ("javascript", "js", "node"):
            return {
                "error": "JavaScript is not supported in the SmartInterview coding judge. Please use Python or Java.",
                "results": [],
            }
        if lang in ("python", "py"):
            return cls.execute_python(code, entry_point, test_cases)
        elif lang in ("java", "javac"):
            return cls.execute_java(code, entry_point, test_cases)
        else:
            return {
                "error": f"Unsupported language '{language}'. Supported languages: python, java.",
                "results": [],
            }

    @classmethod
    def evaluate_submission(
        cls,
        code: str,
        language: str,
        entry_point: str,
        sample_tests: List[Dict[str, Any]],
        hidden_tests: List[Dict[str, Any]],
        scenario_title: str,
        task_description: str
    ) -> Dict[str, Any]:
        """
        Runs both sample and hidden test cases, determines overall score,
        and generates engineering scenario critique.
        """
        all_tests = []
        for t in sample_tests:
            item = dict(t)
            item["is_hidden"] = False
            all_tests.append(item)
        for t in hidden_tests:
            item = dict(t)
            item["is_hidden"] = True
            all_tests.append(item)

        exec_res = cls.run_tests(code, language, entry_point, all_tests)
        global_error = exec_res.get("error")
        results = exec_res.get("results", [])

        if global_error or not results:
            return {
                "status": "error" if not global_error or "timed out" not in global_error.lower() else "timeout",
                "score": 0.0,
                "passed_tests": 0,
                "total_tests": len(all_tests),
                "execution_time_ms": 0.0,
                "test_results": results,
                "global_error": global_error,
                "feedback": f"Execution halted with error: {global_error}",
                "rubric": {
                    "correctness": f"0/{len(all_tests)} tests passed",
                    "edge_cases": "Not available",
                    "performance": "Not measured",
                    "complexity": "Not assessed automatically",
                }
            }

        passed_count = sum(1 for r in results if r.get("passed"))
        total_count = len(results)
        score = round((passed_count / total_count) * 100, 1) if total_count > 0 else 0.0
        avg_time = round(sum(r.get("duration_ms", 0.0) for r in results) / total_count, 2) if total_count > 0 else 0.0

        sample_passed = sum(1 for i, r in enumerate(results) if i < len(sample_tests) and r.get("passed"))
        hidden_passed = sum(1 for i, r in enumerate(results) if i >= len(sample_tests) and r.get("passed"))
        hidden_total = len(hidden_tests)

        status = "passed" if passed_count == total_count else ("failed" if passed_count == 0 else "partially_passed")

        feedback_paragraphs = []
        if score == 100:
            feedback_paragraphs.append(
                f"All {total_count} test cases passed for the '{scenario_title}' scenario; average measured runtime was {avg_time}ms."
            )
            feedback_paragraphs.append(
                "Asymptotic complexity is not inferred automatically; compare your implementation with the note-derived target in the problem statement."
            )
        elif score >= 60:
            feedback_paragraphs.append(
                f"Solid progress: {passed_count}/{total_count} test cases passed, but one or more boundary or edge cases failed."
            )
            failed_tests = [r for r in results if not r.get("passed")]
            if failed_tests:
                failed_sample = failed_tests[0]
                feedback_paragraphs.append(
                    f"Check failure in '{failed_sample.get('name')}': Expected {json.dumps(failed_sample.get('expected'))}, but got {json.dumps(failed_sample.get('actual'))}."
                )
        else:
            feedback_paragraphs.append(
                f"The algorithm only resolved {passed_count} of {total_count} scenarios. Ensure your logic adheres strictly to the problem constraints and boundary conditions."
            )
            if results and results[0].get("error"):
                feedback_paragraphs.append(f"Runtime issue detected: {results[0].get('error')[:200]}")

        # Hide hidden test input details for privacy
        sanitized_results = []
        for i, r in enumerate(results):
            is_hidden = i >= len(sample_tests)
            if is_hidden:
                sanitized_results.append({
                    "test_index": r["test_index"],
                    "name": f"Hidden Edge Case #{i - len(sample_tests) + 1}",
                    "is_hidden": True,
                    "passed": r["passed"],
                    "duration_ms": r["duration_ms"],
                    "error": "Failed hidden assertion" if not r["passed"] and not r.get("error") else (r.get("error")[:150] if r.get("error") else None)
                })
            else:
                sanitized_results.append({
                    "test_index": r["test_index"],
                    "name": r["name"],
                    "is_hidden": False,
                    "input": r["input"],
                    "expected": r["expected"],
                    "actual": r["actual"],
                    "passed": r["passed"],
                    "stdout": r["stdout"],
                    "error": r["error"],
                    "duration_ms": r["duration_ms"],
                })

        return {
            "status": status,
            "score": score,
            "passed_tests": passed_count,
            "total_tests": total_count,
            "execution_time_ms": avg_time,
            "test_results": sanitized_results,
            "feedback": " ".join(feedback_paragraphs),
            "rubric": {
                "correctness": f"{passed_count}/{total_count} tests passed",
                "edge_cases": f"{hidden_passed}/{hidden_total} hidden tests passed" if hidden_total else "No hidden tests configured",
                "performance": f"Measured average runtime: {avg_time}ms",
                "complexity": "Not assessed automatically",
            }
        }
