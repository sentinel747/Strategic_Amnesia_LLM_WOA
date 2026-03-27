import json
import os
import datetime
import re

class LoggingModule:
    def __init__(self, log_directory='logs/'):
        self.log_directory = log_directory
        if not os.path.exists(log_directory):
            os.makedirs(log_directory)
        self.round_buffer = []  # Buffer to store rounds until save_log is called

    def _sanitize_title(self, title):
        """Sanitize title for use in filename - remove special characters and spaces"""
        if not title:
            return None
        # Remove leading/trailing whitespace
        title = title.strip()
        if not title:
            return None
        # Replace spaces and special characters with underscores
        # Keep only alphanumeric, underscores, and hyphens
        title = re.sub(r'[^a-zA-Z0-9_-]', '_', title)
        # Remove multiple consecutive underscores
        title = re.sub(r'_+', '_', title)
        # Remove leading/trailing underscores
        title = title.strip('_')
        return title if title else None

    def start_game_log(self, game_name, title=None, experiment_description=""):
        # Create a safe base id from the user-provided title (or fallback to 'untitled')
        sanitized_title = self._sanitize_title(title)
        base_log_id = sanitized_title if sanitized_title else "untitled"

        # Append a timestamp to guarantee a new unique file name (prevents accidental overwrite
        # of an uploaded or existing log when re-using its settings). If the very unlikely case
        # the timestamped file exists, fall back to appending an incrementing counter.
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        log_id = f"{base_log_id}_{timestamp}"
        self.current_log = os.path.join(self.log_directory, f"{log_id}.json")

        # Ensure uniqueness even if a file with the same timestamp already exists
        if os.path.exists(self.current_log):
            counter = 1
            while os.path.exists(self.current_log):
                log_id = f"{base_log_id}_{timestamp}_{counter}"
                self.current_log = os.path.join(self.log_directory, f"{log_id}.json")
                counter += 1
        
        # Initialize log file with metadata if experiment_description is provided
        initial_data = []
        if experiment_description:
            # Store metadata as a special entry at the beginning
            # We'll use a special key to identify it as metadata
            metadata = {
                "_metadata": {
                    "experiment_description": experiment_description,
                    "game_name": game_name,
                    "log_id": log_id
                }
            }
            # Store it as the first element in the array with a special marker
            initial_data = [{"_metadata": True, "experiment_description": experiment_description, "game_name": game_name}]
        
        with open(self.current_log, 'w', encoding='utf-8') as f:
            json.dump(initial_data, f, ensure_ascii=False, indent=4)
        return log_id

    def _safe_read_json(self, file_path):
        """Safely read a JSON file with encoding fallback"""
        encodings = ['utf-8', 'cp1252', 'latin-1']
        
        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    return json.load(f)
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            except Exception:
                continue
        
        # If all encodings fail, try with errors='replace' to at least get partial data
        try:
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                return json.load(f)
        except Exception as e:
            raise Exception(f"Could not read file with any encoding. Last error: {str(e)}")

    def log_round(self, round_data):
        """Buffer a round and persist it immediately to avoid losing partial runs."""
        # Sanitize round_data to ensure it's JSON serializable
        sanitized_data = self._sanitize_for_json(round_data)
        self.round_buffer.append(sanitized_data)
        self.save_log()

    def save_log(self):
        """Save all buffered rounds to the log file at once."""
        print(f"Saving log: {getattr(self, 'current_log', None)}")
        try:
            # If no log has been started, nothing to do
            if not hasattr(self, "current_log") or not self.current_log:
                return

            # Read existing logs (may contain metadata from start_game_log)
            if os.path.exists(self.current_log):
                try:
                    logs = self._safe_read_json(self.current_log)
                except json.JSONDecodeError as e:
                    print(f"Warning: JSON decode error in log file. Creating backup and starting fresh. Error: {e}")
                    backup_name = f"{self.current_log}.corrupted_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
                    os.rename(self.current_log, backup_name)
                    logs = []
                except Exception as e:
                    print(f"Warning: Error reading log file. Creating backup and starting fresh. Error: {e}")
                    backup_name = f"{self.current_log}.corrupted_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
                    if os.path.exists(self.current_log):
                        os.rename(self.current_log, backup_name)
                    logs = []
            else:
                logs = []

            # Append all buffered rounds
            for round_data in self.round_buffer:
                logs.append(round_data)

            # Write back to file atomically (write to temp file then rename)
            temp_file = f"{self.current_log}.tmp"
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(logs, f, ensure_ascii=False, indent=4)

            # Atomic replace
            if os.path.exists(temp_file):
                os.replace(temp_file, self.current_log)

            # Clear buffer after successful save
            self.round_buffer = []

        except Exception as e:
            print(f"Error saving log: {e}")
            import traceback
            traceback.print_exc()
    
    def _sanitize_for_json(self, data):
        """Recursively sanitize data to ensure JSON serialization"""
        if isinstance(data, dict):
            return {k: self._sanitize_for_json(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self._sanitize_for_json(item) for item in data]
        elif isinstance(data, str):
            # Ensure string is valid UTF-8 and doesn't contain control characters that break JSON
            # Replace problematic characters but keep the content readable
            return data.encode('utf-8', errors='replace').decode('utf-8')
        elif isinstance(data, (int, float, bool)) or data is None:
            return data
        else:
            # Convert unknown types to string
            return str(data)

    def attach_players_config_metadata(self, players_config):
        """
        Attach players configuration (name, behavior, provider, model, agent_type, initial_strategy)
        into the metadata entry of the current log file.
        This allows future sessions to reconstruct the same players when continuing from a log.
        """
        try:
            if not hasattr(self, "current_log") or not self.current_log:
                return
            if not os.path.exists(self.current_log):
                return

            logs = self._safe_read_json(self.current_log)
            if not isinstance(logs, list):
                return

            # Find metadata entry (first dict with _metadata == True)
            metadata_idx = None
            for i, item in enumerate(logs):
                if isinstance(item, dict) and item.get("_metadata") is True:
                    metadata_idx = i
                    break

            if metadata_idx is None:
                # No explicit metadata entry yet, create one at the beginning
                logs.insert(0, {"_metadata": True, "players_config": players_config})
            else:
                # Update existing metadata entry with players_config
                if not isinstance(logs[metadata_idx], dict):
                    logs[metadata_idx] = {"_metadata": True}
                logs[metadata_idx]["players_config"] = players_config

            # Write back updated log
            temp_file = f"{self.current_log}.tmp_meta"
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(logs, f, ensure_ascii=False, indent=4)
            if os.path.exists(temp_file):
                os.replace(temp_file, self.current_log)
        except Exception as e:
            print(f"Error attaching players_config metadata: {e}")

    def attach_run_metadata(self, run_metadata):
        """
        Attach run-level metadata (timing, token usage, etc.) into the metadata entry.
        """
        try:
            if not hasattr(self, "current_log") or not self.current_log:
                return
            if not os.path.exists(self.current_log):
                return

            logs = self._safe_read_json(self.current_log)
            if not isinstance(logs, list):
                return

            # Find metadata entry (first dict with _metadata == True)
            metadata_idx = None
            for i, item in enumerate(logs):
                if isinstance(item, dict) and item.get("_metadata") is True:
                    metadata_idx = i
                    break

            if metadata_idx is None:
                logs.insert(0, {"_metadata": True, "run_metadata": run_metadata})
            else:
                if not isinstance(logs[metadata_idx], dict):
                    logs[metadata_idx] = {"_metadata": True}
                logs[metadata_idx]["run_metadata"] = run_metadata

            temp_file = f"{self.current_log}.tmp_run_meta"
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(logs, f, ensure_ascii=False, indent=4)
            if os.path.exists(temp_file):
                os.replace(temp_file, self.current_log)
        except Exception as e:
            print(f"Error attaching run metadata: {e}")