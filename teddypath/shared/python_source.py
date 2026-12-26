"""Check a Python module's syntax and scopes without importing or running it."""
import ast


def checked_module(source: str, filename: str) -> ast.Module:
    tree = ast.parse(source, filename=filename, feature_version=(3, 11))
    # The parser accepts invalid scopes such as a return outside a function.
    compile(tree, filename, "exec", dont_inherit=True)
    return tree
