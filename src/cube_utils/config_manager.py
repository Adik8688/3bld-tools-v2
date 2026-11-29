import os
import json
from importlib.resources import files

def load_config():
    config_filename = "config.json"
    
    # Option 1: Use an environment variable if set.
    config_dir = os.getenv("MY_PACKAGE_CONFIG_DIR")
    if config_dir:
        config_path = os.path.join(config_dir, config_filename)
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                return json.load(f)
    
    # Option 2: Default to the current working directory (often the project root)
    # Option 2: Project configuration (src/config.json)
    config_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        config_filename,
    )

    if os.path.exists(config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
        
    # Option 3: Fallback to the package's default configuration
    default_config_path = files("cube_utils").joinpath("default_config.json")
    with open(default_config_path, "r", encoding="utf-8") as f:
        return json.load(f)