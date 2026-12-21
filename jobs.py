"""List recent state.apply jobs of the built-in Salt (read-only)."""
import raas
t = raas.bearer()
print(f"{'user':<46} {'fun':<12} {'targets':>7}  state")
for x in raas.rpc('cmd', 'get_cmds', {'limit': 40}, t)['ret']['results']:
    if x['fun'] != 'state.apply':
        continue
    print(f"{x['user']:<46} {x['fun']:<12} {x['expected']:>7}  {x['state']}")
