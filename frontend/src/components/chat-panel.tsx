import { useState, useRef, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { fetchApi } from "@/lib/api";
import { MessageCircle, Send, Loader2, Trash2 } from "lucide-react";

type Message = { role: "user" | "model"; text: string };

export function ChatPanel() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const send = async () => {
    const msg = input.trim();
    if (!msg || loading) return;
    setInput("");
    setMessages((prev) => [...prev, { role: "user", text: msg }]);
    setLoading(true);
    setError(null);
    try {
      const res = await fetchApi("/chat", {
        method: "POST",
        body: JSON.stringify({ message: msg }),
      });
      const data = await res.json();
      if (data.ok && data.response) {
        setMessages((prev) => [...prev, { role: "model", text: data.response }]);
      } else {
        const err = data.error || "Could not get a response.";
        setError(err);
        setMessages((prev) => [...prev, { role: "model", text: err }]);
      }
    } catch (err) {
      const errMsg = err instanceof Error ? err.message : "Network error";
      setError(errMsg);
      setMessages((prev) => [...prev, { role: "model", text: errMsg }]);
    } finally {
      setLoading(false);
    }
  };

  const clear = async () => {
    try {
      await fetchApi("/chat/clear", { method: "POST" });
      setMessages([]);
      setError(null);
    } catch {
      setMessages([]);
    }
  };

  return (
    <div className="rounded-xl border bg-card shadow-sm overflow-hidden">
      <div className="flex items-center gap-2 border-b bg-muted/50 px-4 py-3">
        <MessageCircle className="h-5 w-5 text-primary" />
        <h2 className="text-lg font-semibold text-foreground">Ask a question</h2>
      </div>
      <p className="text-xs text-muted-foreground px-4 py-2 border-b">
        Chat about hypertension, diet, lifestyle, or medications. Conversation continues below.
      </p>
      <div className="min-h-[200px] max-h-[360px] overflow-y-auto p-4 flex flex-col gap-3 bg-muted/20">
        {messages.length === 0 && !loading && (
          <p className="text-sm text-muted-foreground text-center py-8">
            Send a message to start the conversation.
          </p>
        )}
        {messages.map((m, i) => (
          <div
            key={i}
            className={`max-w-[85%] rounded-lg px-4 py-2.5 text-sm whitespace-pre-wrap ${
              m.role === "user"
                ? "ml-auto bg-primary text-primary-foreground"
                : "bg-card border border-border text-foreground"
            } ${error && m.role === "model" && m.text === error ? "border-destructive text-destructive" : ""}`}
          >
            {m.text}
          </div>
        ))}
        {loading && (
          <div className="flex items-center gap-2 text-muted-foreground text-sm">
            <Loader2 className="h-4 w-4 animate-spin" />
            <span>Thinking…</span>
          </div>
        )}
        <div ref={bottomRef} />
      </div>
      <div className="flex gap-2 p-4 border-t bg-background">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && send()}
          placeholder="Type your question..."
          className="flex-1 rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2"
          disabled={loading}
        />
        <Button type="button" onClick={send} disabled={loading || !input.trim()}>
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Send className="h-4 w-4" />
          )}
        </Button>
      </div>
      <div className="px-4 pb-3">
        <Button variant="ghost" size="sm" onClick={clear} className="text-muted-foreground">
          <Trash2 className="h-4 w-4 mr-1" />
          New conversation
        </Button>
      </div>
    </div>
  );
}
