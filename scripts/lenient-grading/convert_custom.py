"""Convert custom "_out"-style CodeRunner templates/tests to lenient grading.

Reads custom28.json (from export_custom.php) and writes custom28_new.json with the new
template and rewritten testcodes. Every rewrite keeps the original check true, so a
response that passed before still passes.
"""
import json
import re
import sys

HELPERS = '''import ast as __ftds_ast
import re as __ftds_re
import unicodedata as __ftds_unicodedata

# FTDS lenient grading: the answer runs block by block (one broken line only costs what
# depends on it) and text checks ignore Vietnamese diacritics, case, spacing and punctuation.


def __ftds_blocks(lines):
    i, n = 0, len(lines)
    while i < n:
        if not lines[i].strip():
            i += 1
            continue
        for j in range(i + 1, n + 1):
            if j < n:
                nxt = lines[j]
                if not nxt.strip() or nxt[0] in ' \\t' or nxt.lstrip().startswith(
                        ('else', 'elif', 'except', 'finally', ')', ']', '}')):
                    continue
            try:
                yield __ftds_ast.parse('\\n'.join(lines[i:j]))
            except SyntaxError:
                continue
            i = j
            break
        else:
            try:
                yield __ftds_ast.parse(lines[i])
            except SyntaxError:
                pass
            i += 1


def __ftds_run_blocks(source, namespace, keep_last=False):
    blocks = list(__ftds_blocks(source.splitlines()))
    for index, tree in enumerate(blocks):
        try:
            if keep_last and index == len(blocks) - 1 and tree.body and isinstance(tree.body[-1], __ftds_ast.Expr):
                exec(compile(__ftds_ast.Module(body=tree.body[:-1], type_ignores=[]), '<student>', 'exec'), namespace)
                namespace['__last_expression_value__'] = eval(
                    compile(__ftds_ast.Expression(body=tree.body[-1].value), '<student>', 'eval'), namespace)
            else:
                exec(compile(tree, '<student>', 'exec'), namespace)
        except BaseException:
            pass


def __ftds_norm(text):
    text = __ftds_unicodedata.normalize('NFD', str(text).replace('đ', 'd').replace('Đ', 'D'))
    text = ''.join(ch for ch in text if __ftds_unicodedata.category(ch) != 'Mn').lower()
    tokens = __ftds_re.findall(r'-?\\d+(?:\\.\\d+)?(?:e[-+]?\\d+)?|[a-z]+|[\\[\\](){}]', text)
    tokens = ['%.10g' % float(t) if t[-1].isdigit() else t for t in tokens]
    return ' ' + ' '.join(tokens) + ' '


def __ftds_has(needle, text):
    return needle in text or __ftds_norm(needle) in __ftds_norm(text)


'''

TEST_WRAPPER = '''try:
    exec(compile("""{{ TEST.testcode | e('py') }}""", '<test>', 'exec'), globals())
except Exception as __ftds_error:
    print('Sai: lỗi khi kiểm tra (%s: %s)' % (type(__ftds_error).__name__, __ftds_error))'''

AST_BLOCK = re.compile(
    r'__tree = __ast\.parse\(__student_answer__\)\n.*?exec\(compile\(__tree, "<student>", "exec"\), __namespace\)\n',
    re.S)
AST_REPLACEMENT = '''__buffer = __io.StringIO()
with __cl.redirect_stdout(__buffer), __cl.redirect_stderr(__io.StringIO()):
    __ftds_run_blocks(__student_answer__, __namespace, keep_last=True)
'''

TEST_REWRITES = [
    # _out.rstrip("\n") == expected_output  ->  normalised equality (exact equality implies it)
    (re.compile(r'(_?_out)\.rstrip\("\\n"\) == (\w+)'), r'__ftds_norm(\1) == __ftds_norm(\2)'),
    # output_lines[:1] == [expected_message]  ->  per-line normalised equality
    (re.compile(r'output_lines\[([^\]]*)\] == \[([^\]]*)\]'),
     r'[__ftds_norm(__x) for __x in output_lines[\1]] == [__ftds_norm(__x) for __x in [\2]]'),
    # "literal" in _out  ->  exact OR normalised containment
    (re.compile(r'''(["'])([^"'\n]+)\1 in (_?_out|__txt)\b'''), r'__ftds_has(\1\2\1, \3)'),
]


def convert_template(template: str) -> str:
    if '__ftds_run_blocks' in template:
        raise ValueError('already converted')
    template = template.replace('\r\n', '\n')
    if 'exec(__student_answer__, __ns)' in template:
        template = template.replace('exec(__student_answer__, __ns)', '__ftds_run_blocks(__student_answer__, __ns)')
    else:
        template, count = AST_BLOCK.subn(AST_REPLACEMENT, template)
        if count != 1:
            raise ValueError('unknown template shape')
    if template.count('{{ TEST.testcode }}') != 1:
        raise ValueError('expected one TEST.testcode')
    return HELPERS + template.replace('{{ TEST.testcode }}', TEST_WRAPPER)


def convert_test(code: str) -> str:
    for pattern, replacement in TEST_REWRITES:
        code = pattern.sub(replacement, code)
    return code


def main() -> None:
    src = json.load(open(sys.argv[1]))
    out = {}
    for qid, q in src.items():
        tests = {}
        for t in q['tests']:
            new = convert_test(t['testcode'])
            if new != t['testcode']:
                tests[str(t['id'])] = new
        out[qid] = {'template': convert_template(q['template']), 'tests': tests}
        print(qid, 'tests rewritten:', len(tests))
    json.dump(out, open(sys.argv[2], 'w'), ensure_ascii=False)


if __name__ == '__main__':
    main()
