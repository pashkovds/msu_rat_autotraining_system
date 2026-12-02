import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from contextlib import asynccontextmanager
from logger import main_logger

from state_manager import StateManager
from environment import State, Environment, initial_state



class ConnectionManager:
    def __init__(self, queue_external, queue_notify):
        self.subscribers = set()
        self.queue_external = queue_external
        self.queue_notify = queue_notify

    @asynccontextmanager
    async def subscribe(self, subscriber):
        self.subscribers.add(subscriber)
        try:
            yield
        finally:
            if subscriber in self.subscribers:
                self.subscribers.remove(subscriber)
        
    async def handle_websocket(self, websocket: WebSocket):
        await websocket.accept()
        async with self.subscribe(websocket):
            # Send current state on connection
            main_logger.info("ConnectionManager.handle_websocket  - Sending initial state")
            await websocket.send_json({'message':'subscribed'})
            
            # Handle incoming events
            while True:
                try:
                    main_logger.info("ConnectionManager.handle_websocket - Waiting for messages to process")
                    event_data = await websocket.receive_json()
                    main_logger.info("ConnectionManager.handle_websocket - Received messages for processing")
                    main_logger.info(str(event_data))
                    await self.queue_external.path(event_data)
                except WebSocketDisconnect:
                    break
                except Exception as e:
                    main_logger.info(str(e))
                    break

    
    async def once_notify_subscribers(self):
        for subscriber in self.subscribers:
            try:
                main_logger.info("ConnectionManager.notify_subscribers - sending message to subscriber")
                await subscriber.send_json({'message':'notify_once'})
            except Exception:
                # Remove disconnected subscribers
                self.subscribers.remove(subscriber)

    async def notify_subscribers(self):
        while True:
            try:
                main_logger.info("ConnectionManager.notify_subscribers Waiting for notification messages")
                event = await self.queue_notify.get()
                main_logger.info("ConnectionManager.notify_subscriber Received notification messages")
                for subscriber in self.subscribers:
                    try:
                        main_logger.info("ConnectionManager.notify_subscriber sending to subscriber")
                        main_logger.info(str(event))
                        result = await subscriber.send_json(event)
                    except Exception as e:
                        # Remove disconnected subscribers
                        main_logger.info(str(e))
                        self.subscribers.remove(subscriber)
                self.queue_notify.task_done()
            except Exception as e:
                    main_logger.info(str(e))



state_manager = StateManager(
    initial_state = initial_state
)
environment = Environment(
    state_manager = state_manager
)

connection_manager = ConnectionManager(
    queue_external = state_manager.queue_external, 
    queue_notify = state_manager.queue_notify
)



@asynccontextmanager
async def lifespan(app: FastAPI):
    main_logger.info('Service start')
    asyncio.create_task(connection_manager.notify_subscribers())
    asyncio.create_task(environment.environment_loop())
    # Start background tasks
    yield
    main_logger.info('Service stop')
    
app = FastAPI(lifespan=lifespan)

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await connection_manager.handle_websocket(websocket)

@app.get("/notify")
async def call_notify():
    main_logger.info('Notification called')
    await connection_manager.queue_notify.path({'message':'notify'})
    return {'status':'ok'}

@app.get("/schema")
async def call_schema():
    main_logger.info('schema_called')
    return state_manager.state.model_json_schema()

@app.get("/state")
async def call_state():
    main_logger.info('state_called')
    return state_manager.state.model_dump()



if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)