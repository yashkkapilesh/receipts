# Record the README demo GIF with vhs (https://github.com/charmbracelet/vhs):
#   pip install -e . && vhs docs/demo.tape
Output docs/demo.gif
Set FontSize 16
Set Width 1200
Set Height 720
Set Theme "GitHub Dark"
Set TypingSpeed 40ms

Type "receipts --demo | head -24"
Enter
Sleep 4s
Type "receipts examples/prd-smart-reminders.md -e examples/research --out-dir receipts-report -q --fail-under 50; echo exit=$?"
Enter
Sleep 3s
Type "ls receipts-report"
Enter
Sleep 3s
