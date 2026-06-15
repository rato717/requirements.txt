from http import client
import json
from uuid import uuid4

from fastapi import FastAPI, WebSocket, WebSocketDisconnect,Request
from fastapi.responses import HTMLResponse

from fastapi.templating import Jinja2Templates
app = FastAPI()

templates = Jinja2Templates(directory="templates")

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)


manager = ConnectionManager()

manager_mc = ConnectionManager()

@app.get("/", response_class=HTMLResponse)
async def get(request:Request):
    return templates.TemplateResponse(request=request, name="index.html", context={})

@app.get("/simple", response_class=HTMLResponse)
async def get(request:Request):
    return templates.TemplateResponse(request=request, name="websock.html", context={})

@app.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: int):
    await manager.connect(websocket)
    async def mc_send(cmd):
        await manager_mc.broadcast(
            json.dumps(
                {
                    "header": {
                        "version": 1,
                        "requestId": str(uuid4()),
                        "messagePurpose": "commandRequest",
                        "messageType": "commandRequest",
                    },
                    "body": {
                        "version": 1,
                        "commandLine": cmd,
                        "origin": {"type": "player"},
                    },
                }
            )
        )
    try:
        while True:
            data = await websocket.receive_text()
            await mc_send(data)
            msg =             json.dumps(
                {
                    "header": {
                        "version": 1,
                        "requestId": str(uuid4()),
                        "messagePurpose": "commandRequest",
                        "messageType": "commandRequest",
                    },
                    "body": {
                        "version": 1,
                        "commandLine": data,
                        "origin": {"type": "player"},
                    },
                }
            )
            await manager.send_personal_message(f"You wrote: {msg}", websocket)
            #await manager.broadcast(f"Client #{client_id} says: {data}")
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        await manager.broadcast(f"Client #{client_id} left the chat")

@app.websocket("/mc")
async def websocket_endpoint(websocket: WebSocket):
    
    await manager_mc.connect(websocket)
    msg = {
        "header": {
            "version": 1,
            "requestId": "",
            "messageType": "commandRequest",
            "messagePurpose": "subscribe",
        },
        "body": {"eventName": "PlayerMessage"},
    }
    

    try:

        await manager_mc.send_personal_message(json.dumps(msg), websocket)
        
        while True:
            data_str = await websocket.receive_text()
            

            data = {}
            data = json.loads(data_str)
            
            if "body" in data:
                if "message" in data["body"]:
                    msg_text = data["body"]["message"]
            
                    await manager.broadcast(f"Client #mc says: {msg_text}")
    except WebSocketDisconnect:
        manager_mc.disconnect(websocket)
        await manager.broadcast(f"Client #mc left the chat")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("websocket:app", host="127.0.0.1", port=8000, reload=True)