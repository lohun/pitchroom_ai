const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";

export interface AudioMessage {
  type: "audio" | "transcript" | "response" | "error" | "end";
  data?: string;
  transcript?: string;
  session_id?: string;
}

type MessageHandler = (message: AudioMessage) => void;

class AudioWebSocket {
  private ws: WebSocket | null = null;
  private sessionId: string | null = null;
  private token: string | null = null;
  private handlers: Set<MessageHandler> = new Set();
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 3;
  private reconnectDelay = 1000;

  connect(sessionId: string, token: string): Promise<void> {
    return new Promise((resolve, reject) => {
      this.sessionId = sessionId;
      this.token = token;

      const url = `${WS_URL}/ws/session/${sessionId}`;
      this.ws = new WebSocket(url);

      this.ws.onopen = () => {
        this.ws?.send(JSON.stringify({ type: "auth", token }));
        this.reconnectAttempts = 0;
        resolve();
      };

      this.ws.onmessage = (event) => {
        try {
          const message: AudioMessage = JSON.parse(event.data);
          this.handlers.forEach((handler) => handler(message));
        } catch (error) {
          console.error("Failed to parse WebSocket message:", error);
        }
      };

      this.ws.onerror = (error) => {
        console.error("WebSocket error:", error);
        reject(error);
      };

      this.ws.onclose = () => {
        if (this.reconnectAttempts < this.maxReconnectAttempts) {
          this.reconnectAttempts++;
          setTimeout(() => {
            if (this.sessionId && this.token) {
              this.connect(this.sessionId, this.token).catch(console.error);
            }
          }, this.reconnectDelay * this.reconnectAttempts);
        }
      };
    });
  }

  sendAudio(audioData: ArrayBuffer): void {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(audioData);
    }
  }

  sendTranscript(transcript: string): void {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type: "transcript", transcript }));
    }
  }

  onMessage(handler: MessageHandler): () => void {
    this.handlers.add(handler);
    return () => {
      this.handlers.delete(handler);
    };
  }

  disconnect(): void {
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
    this.sessionId = null;
    this.token = null;
    this.handlers.clear();
  }

  isConnected(): boolean {
    return this.ws?.readyState === WebSocket.OPEN;
  }
}

export const audioWs = new AudioWebSocket();