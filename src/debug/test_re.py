import re

# Your corrupted HTML snippet showing the premature closing:
html_snippet = '<img src="http://localhost/pluginfile.php/1526/mod_page/content/0/filename.png"/> alt=""Mini and her father...""'

# The pattern to search for:
# 1. (\.png): Matches the literal ".png" extension.
# 2. ("): Matches the closing quote of the src attribute value.
# 3. (/): Matches the self-closing slash.
# 4. (>): Matches the closing angle bracket.
# The parentheses create capture groups, but for a direct substitution, we don't strictly need them here.

# --- PATTERN ---
pattern = r'\.png"\/>'

# --- REPLACEMENT ---
# We replace the matched pattern with the correct ending:
# 1. The literal ".png" extension.
# 2. The closing quote mark.
replacement = r'.png"'

# Perform the substitution
fixed_html = re.sub(pattern, replacement, html_snippet)

print("Original:", html_snippet)
print("Fixed:   ", fixed_html)
