# =============================================================================
# Website: reading the code of iteration 2 from its notebook
# -----------------------------------------------------------------------------
# What this file does:
#   Python cannot import a notebook directly. This file reads the cells of
#   iteration 2 and runs only what defines the method: imports, functions,
#   settings and the list of detectors. The steps that show results are skipped.
#   So the notebook is the only place with the method, and a change there reaches
#   the website and the tests.
#
# Agenda:
#   1. Settings
#   2. Reading the notebook
#
# How to use:
#   from website.load_notebook import iteration_2
# =============================================================================


# -----------------------------------------------------------------------------
# 1. Settings
# -----------------------------------------------------------------------------

# Import ast to split code into its single statements.
import ast
# Import json, because a notebook is a JSON file.
import json
# Import os to change the working folder for a moment.
import os
# Import Path to find the notebook.
from pathlib import Path
# Import ModuleType to store the code like an imported file.
from types import ModuleType

# Set the notebook with the method.
NOTEBOOK = Path(__file__).resolve().parent.parent / "iteration_2_prediction" / "detection_and_prediction.ipynb"
# List the names in small letters that belong to the method; settings are recognised by their capital letters.
OTHER_NAMES = ["detectors", "rng"]


# -----------------------------------------------------------------------------
# 2. Reading the notebook
# -----------------------------------------------------------------------------

# Define a function that decides whether a statement belongs to the method.
def is_definition(statement):
    """Take one statement of the notebook; return True for imports, functions, settings and the list of detectors."""
    # Check whether it is an import or a function.
    if isinstance(statement, (ast.Import, ast.ImportFrom, ast.FunctionDef)):
        # Keep it.
        return True
    # Check whether it is anything else than storing a value.
    if not isinstance(statement, ast.Assign):
        # Skip it, for example a print or a loop.
        return False
    # Find what the value is stored in.
    target = statement.targets[0]
    # Check whether it is an entry of a dict, such as detectors["CUSUM"].
    if isinstance(target, ast.Subscript):
        # Use the dict itself.
        target = target.value
    # Keep it when its name is written in capital letters or is in the list above.
    return isinstance(target, ast.Name) and (target.id.isupper() or target.id in OTHER_NAMES)


# Define a function that loads the method from the notebook.
def load_notebook():
    """Return the settings and functions of the notebook, to be used like an imported file."""
    # Read the notebook.
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    # Create an empty place for the code.
    module = ModuleType("iteration_2")
    # Remember the working folder.
    own_folder = Path.cwd()
    # Go to the folder of the notebook, because it looks for the data from there.
    os.chdir(NOTEBOOK.parent)
    # Make sure the working folder is restored, even after an error.
    try:
        # Go through the cells.
        for cell in notebook["cells"]:
            # Skip the cells with text.
            if cell["cell_type"] != "code":
                # Go on with the next cell.
                continue
            # Split the code of the cell into its statements.
            code = ast.parse("".join(cell["source"]))
            # Keep only the statements that define the method.
            code.body = [statement for statement in code.body if is_definition(statement)]
            # Run them.
            exec(compile(code, str(NOTEBOOK), "exec"), module.__dict__)
    # Do this in every case.
    finally:
        # Go back to the working folder.
        os.chdir(own_folder)
    # Return the settings and functions.
    return module


# Load the method once, so the website and the tests share it.
iteration_2 = load_notebook()
