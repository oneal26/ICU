"""
agent-config.py

Configuration schema and loader for the ICU agent.
Defines the AgentConfigSchema and functions to load and reload configuration from YAML.
"""

from typing import Optional, Union
from pydantic import BaseModel, ValidationError, field_validator
from shared import EventType
from pathlib import Path
from enum import Enum
import logging
import yaml
from time import sleep
from jinja2 import Template

logger = logging.getLogger(__name__)
_config = None

class LogLevel(str, Enum):
    INFO = 'INFO'
    DEBUG = 'DEBUG'
    WARNING = 'WARNING'
    ERROR = 'ERROR'
    CRITICAL = 'CRITICAL'

class LoggingConfig(BaseModel):
    log_level: LogLevel = LogLevel.INFO
    log_file: Optional[Path] = None

class AgentConfigSchema(BaseModel):
    """
    Pydantic model representing the agent configuration schema.

    Attributes:
        name: Name of the agent.
        description: Description of the agent's purpose.
        monitored_paths: List of filesystem paths to monitor.
        exclusions: List of paths or patterns to exclude from monitoring.
        event_types: List of event types to monitor.
        collector_address: Address of the central collector.
        batch_size: Number of events per batch.
        buffer_limits: Buffer size or age limits.
        logging: Logging configuration.
        output: Output configuration.
    """
    name: str = ''
    description: str = ''
    monitored_paths: list[Path] = []
    exclusions: list[Path] = []
    event_types: list[EventType] = []
    collector_address: str = ''
    batch_size: int = 0
    buffer_limits: int = 0
    logging: LoggingConfig = LoggingConfig()
    output: dict[str, Union[str | Path]] = None

    @field_validator('monitored_paths', 'exclusions', mode='before')
    @classmethod
    def convert_paths(cls, v):
        return [Path(p) for p in v]
    
    @field_validator('event_types', mode='before')
    @classmethod
    def convert_event_types(cls, v):
        return [EventType[e] if isinstance(e, str) else e for e in v]

def load_config(conf_path: Path = Path(__file__).parent / 'agent.yaml'):
    """
    Load the agent configuration from a YAML file.

    Args:
        conf_path: Path to the YAML configuration file.

    Returns:
        An instance of AgentConfigSchema with loaded configuration.

    Raises:
        FileNotFoundError: If the config file does not exist.
        OSError: If the file cannot be accessed.
        ValidationError: If the config data is invalid.
    """
    global _config
    try:
        with open(conf_path, 'r') as f:
            _config = AgentConfigSchema(**yaml.safe_load(f)['agent'])
        return _config
    except FileNotFoundError as e:
        logger.error(f'File does not exist: {conf_path}; {e}')
    except OSError as e:
        logger.error(f'Could not access content of {conf_path}; {e}')
    except ValidationError as e:
        logger.error(f'Incorrect attribute types found in {conf_path}')

# Minor redundancy, but could be useful for 
# future iterations
def reload_config(conf_path: Path = Path(__file__).parent / 'agent.yaml'):
    """
    Reload the agent configuration from a YAML file.

    Args:
        conf_path: Path to the YAML configuration file.
            (defaults to 'agent.yaml')
    
    Returns: 
        An instance of AgentConfigSchema with loaded configuration.

    Raises:
        FileNotFoundError: If the config file does not exist.
        OSError: If the file cannot be accessed.
        ValidationError: If the config data is invalid.
    """
    return load_config(conf_path)

if __name__ == '__main__':
    data = load_config()
    data_dict = data.model_dump()
    # print(data.name)

    with open("templates/config-table.j2", mode='r') as f:
        template = Template(f.read())

    print(template.render(data_dict=data_dict))

