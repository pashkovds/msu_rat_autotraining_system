import asyncio
from pydantic import BaseModel
from typing import Any, Optional,  List

from logger import main_logger


def update_nested(state: Any, event: Any) -> None:
        if not isinstance(state, BaseModel) or not isinstance(event, BaseModel):
            return
        
        for field_name, state_value in state:
            event_value = getattr(event, field_name, None)
            if event_value is None:
                continue
    
            #state_value = getattr(state, field_name)
            if isinstance(state_value, BaseModel) and isinstance(event_value, BaseModel):
                update_nested(state_value, event_value)
            elif isinstance(state_value, dict) and isinstance(event_value, dict):
                for key, ev_val in event_value.items():
                    if key in state_value and isinstance(state_value[key], BaseModel) and isinstance(ev_val, BaseModel):
                        update_nested(state_value[key], ev_val)
                    else:
                        state_value[key] = ev_val
            else:
                setattr(state, field_name, event_value)

class StateManager:
    def __init__(self, initial_state: BaseModel):
        self.state = initial_state
        self.queue_external = asyncio.Queue()
        self.queue_notify = asyncio.Queue()
        self.state_lock = asyncio.Lock()

    async def update_state(self, event: BaseModel):
        async with self.state_lock:
            update_nested(self.state, event)
            #await self.queue_notify.path(event.model_dump())
            await self.queue_notify.path(self.state.model_dump())

    async def get_state(self):
        return self.state
    
    async def get_list_events_external(self) -> List:
        """Collect all external events from queue"""
        events = []
        while not self.queue_external.empty():
            try:
                event = self.queue_external.get_nowait()
                events.append(event)
                self.queue_external.task_done()
            except asyncio.QueueEmpty:
                break
        return events