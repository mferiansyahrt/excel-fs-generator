import json
import ast


def safe_parse_string_to_dict(input_string):
    try:
        return json.loads(input_string)
    except json.JSONDecodeError:
        try:
            return ast.literal_eval(input_string)
        except (ValueError, SyntaxError) as e:
            print("Failed to parse string as JSON or Python dict:", e)
            return None
