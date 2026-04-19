from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import time
from pathlib import Path
from config import AgentConfigSchema, load_config
from shared import FileEvent
import logging

logger = logging.getLogger(__file__)
# logging.basicConfig(level=logging.INFO)

class FileEventHandler(FileSystemEventHandler):
    def on_created(self, event):
        logger.warning(f'Created: {event.src_path}')

    def on_modified(self, event):
        logger.info(f'Modified: {event.src_path}')

    def on_deleted(self, event):
        logger.warning(f'Deleted: {event.src_path}')

    def on_moved(self, event):
        logger.warning(f'Moved: {event.src_path} -> {event.dest_path}')

class FileEventMonitor():
    def __init__(self, config: AgentConfigSchema):
        self.config = config
        self.observer = Observer()

    def start(self):
        event_handler = FileEventHandler()
        for path in self.config.monitored_paths:
            self.observer.schedule(event_handler, str(path), recursive=True)
        self.observer.start()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            self.stop()
            

    def stop(self):
        self.observer.stop()
        self.observer.join()
    

if __name__ == '__main__':
    config = load_config()
    monitor = FileEventMonitor(config)
    monitor.start()