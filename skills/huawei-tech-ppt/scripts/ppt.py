"""Single CLI. Original requests retain their original command semantics."""
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True
from fusion import core, mixed, mixed_run


def main():
    args = sys.argv[1:]
    op = args[0] if args else ''
    try:
        api = core()
        if op in ('plan', 'render', 'validate') and len(args) in (2,3) and not args[1].startswith('-'):
            path = Path(args[1])
            request = api.read(path)
            if mixed(request.get('deck', request)):
                result = mixed_run(op, request, path, args[2] if len(args)==3 else None)
                print(json.dumps(result, ensure_ascii=False, indent=2))
                return 0
        return api.main()
    except (KeyError, ValueError, TypeError, OSError, AttributeError, IndexError) as exc:
        print(json.dumps(dict(operation=op, ok=False, error=str(exc)), ensure_ascii=False))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
