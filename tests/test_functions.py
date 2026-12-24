"""Tests for skills/clean-dev/scripts/_functions.py: finding functions, their length, and their parameters.

Run: python3 -m unittest discover -s tests
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "clean-dev" / "scripts"))
from _functions import definition_name, functions  # noqa: E402


class FunctionsTest(unittest.TestCase):
    def assertFunctions(self, path, code, expected):
        """`expected` maps each function's name to (lines, parameters)."""
        self.assertEqual({f.name: (f.lines, f.params) for f in functions(path, code)}, expected)

    def test_python(self):
        self.assertFunctions("a.py", (
            "class Cart:\n"
            "    @property\n"
            "    def total(self):\n"
            "        return 1\n"
            "\n"
            "    async def pay(self, card, *, retry=(1, 2), **extra):\n"
            "        def attempt(n):\n"
            "            return n\n"
            "        return attempt(1)\n"
            "\n"
            "def load(path, mode='a,b'): return path\n"
        ), {"Cart.total": (2, 0), "Cart.pay": (4, 3), "load": (1, 2)})

    def test_python_that_does_not_parse(self):
        self.assertFunctions("a.py", "def broken(:\n", {})

    def test_typescript_functions(self):
        self.assertFunctions("a.ts", (
            "export async function save<T extends { id: string }>(row: T, at = now(1, 2)): Promise<{ ok: boolean }> {\n"
            "  const text = `}${row.id}`\n"
            "  return { ok: /[{]/.test(text) } // }\n"
            "}\n"
            "const sum = (a: number, b: number) => a + b\n"
            "export const List: FC<Props> = ({ items, onPick }) => {\n"
            "  return items\n"
            "}\n"
            "const half = n => n / 2\n"
            "const ratio = (total + 1) / 2\n"
        ), {"save": (4, 2), "sum": (1, 2), "List": (3, 1), "half": (1, 1)})

    def test_typescript_class_methods(self):
        self.assertFunctions("a.ts", (
            "export class Store {\n"
            "  constructor(private db: Db, private clock: Clock,) {\n"
            "    this.db = db\n"
            "  }\n"
            "  static async open(path: string): Promise<Store> {\n"
            "    if (path) {\n"
            "      return new Store(db(path), clock)\n"
            "    }\n"
            "  }\n"
            "}\n"
        ), {"constructor": (3, 2), "open": (5, 1)})

    def test_kotlin(self):
        self.assertFunctions("A.kt", (
            "class Repo(private val clock: Clock) {\n"
            "  fun load(ids: Map<String, Int>, onDone: (Int, Int) -> Unit = { _, _ -> }): Int {\n"
            "    val brace = '{'\n"
            "    return ids.size\n"
            "  }\n"
            "  override suspend fun now() = clock\n"
            "    .instant()\n"
            "}\n"
            "interface Dao {\n"
            "  fun all(): List<Int>\n"
            "}\n"
            "fun <T> List<T>.second(): T = this[1]\n"
        ), {"load": (4, 2), "now": (2, 0), "second": (1, 0)})

    def test_composable_parameters_are_not_counted(self):
        self.assertFunctions("A.kt", (
            "@Composable\n"
            "fun Row(a: Int, b: Int, c: Int, d: Int, e: Int, f: Int, g: Int, h: Int) {\n"
            "  Text()\n"
            "}\n"
        ), {"Row": (3, 0)})

    def test_string_bodies_and_types(self):
        self.assertFunctions("A.kt", 'fun undoKey(id: String): String = "undo:$id"\nfun next(): Int {\n  return 1\n}\n', {"undoKey": (1, 1), "next": (3, 0)})
        self.assertFunctions("a.ts", 'function kind(error: unknown): "timeout" | "invalid" {\n  return "invalid"\n}\n', {"kind": (3, 1)})

    def test_typescript_regex_list_and_long_return_type(self):
        self.assertFunctions("a.ts", (
            "const tokens = [\n  /(?<code>`[^`]+`)/,\n  /`/,\n]\n"
            "export function score(\n  items: Item[],\n): Pick<\n  Result,\n  | 'score'\n  | 'total'\n> {\n  return items\n}\n"
        ), {"score": (9, 1)})

    def test_go(self):
        self.assertFunctions("a.go", (
            "func (s *Store) Save(ctx context.Context, a, b int) (map[string]interface{}, error) {\n"
            "\treturn nil, nil\n"
            "}\n"
        ), {"Save": (3, 3)})

    def test_rust(self):
        self.assertFunctions("a.rs", (
            "impl Store {\n"
            "    pub fn get<'a>(&'a self, key: &'a str) -> Option<&'a str> {\n"
            "        None\n"
            "    }\n"
            "}\n"
        ), {"get": (3, 1)})

    def test_swift_and_java(self):
        self.assertFunctions("A.swift", "struct A {\n  private func go(to place: String, by: Int = 1) -> Int {\n    1\n  }\n}\n", {"go": (3, 2)})
        self.assertFunctions("A.java", "class A {\n  public Map<String, Integer> go(String a) throws E {\n    return x;\n  }\n}\n", {"go": (3, 1)})

    def test_definition_names(self):
        for path, line, name in [
            ("a.ts", "export const useCart = () => {}", "useCart"),
            ("a.ts", "  const local = () => {}", None),
            ("a.py", "class Cart:", "Cart"),
            ("A.kt", "  private fun snapshot(): Int = 1", "snapshot"),
            ("A.kt", "  override fun onCreate() {", None),
        ]:
            with self.subTest(line=line):
                self.assertEqual(definition_name(line, path), name)


if __name__ == "__main__":
    unittest.main()
