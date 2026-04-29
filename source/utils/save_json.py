import json
import os
from loguru import logger

from utils.parse_string import safe_parse_string_to_dict


def save_json_to_path(dict_result, folder_name, file_name, path_this):
    """Save a dictionary (or string) to a JSON file under path_this/folder_name/file_name."""
    os.makedirs(os.path.join(path_this, folder_name), exist_ok=True)

    if isinstance(dict_result, dict):
        data = dict_result
    elif isinstance(dict_result, str):
        data = safe_parse_string_to_dict(dict_result)
    else:
        data = dict_result

    file_path = os.path.join(path_this, folder_name, file_name)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False, default=str)

    logger.success(f'{file_path}')
    print(f"Saved JSON to {file_path}")
    return file_path
