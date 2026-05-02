"""Check that all \\ref{} have matching \\label{} in the paper."""
import re
import os

paper_dir = r'D:\桌面\project\claude-code-source-code\examples\shumo_agent\competition\2025\C题\paper\c100_longrun'

tex_files = []
for root, dirs, files in os.walk(os.path.join(paper_dir, 'sections')):
    for f in files:
        if f.endswith('.tex'):
            tex_files.append(os.path.join(root, f))
tex_files.append(os.path.join(paper_dir, 'main.tex'))

content = ''
for tf in tex_files:
    with open(tf, 'r', encoding='utf-8') as fh:
        content += fh.read() + '\n'

# Find all \label{...}
labels = set()
for m in re.finditer(r'\\label\{([^}]+)\}', content):
    labels.add(m.group(1))

# Find all \ref{...}
refs = set()
for m in re.finditer(r'\\ref\{([^}]+)\}', content):
    refs.add(m.group(1))

# Find all \pageref{...}
for m in re.finditer(r'\\pageref\{([^}]+)\}', content):
    refs.add(m.group(1))

unmatched = refs - labels
unused = labels - refs

print(f'Labels: {len(labels)}')
print(f'Refs: {len(refs)}')
if unmatched:
    print(f'\nUNMATCHED REFS ({len(unmatched)}):')
    for r in sorted(unmatched):
        print(f'  \\ref{{{r}}}')
else:
    print('\nAll refs have matching labels. ✅')

if unused:
    print(f'\nUnused labels ({len(unused)}):')
    for r in sorted(unused):
        print(f'  \\label{{{r}}}')
else:
    print('\nAll labels are referenced. ✅')
