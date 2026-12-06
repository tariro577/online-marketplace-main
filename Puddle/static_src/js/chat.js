(() => {
  const root = document.querySelector("[data-chat]");
  if (!root) return;

  const log = root.querySelector("[data-chat-log]");
  const form = root.querySelector("[data-chat-form]");
  const input = form.querySelector("[name='content']");
  const status = root.querySelector("[data-chat-status]");
  const { conversationId, username } = root.dataset;

  // Keep these in step with the server-rendered bubbles in detail.html.
  const ROW_OWN = "flex justify-end";
  const ROW_OTHER = "flex justify-start";
  const BUBBLE_OWN = "max-w-[85%] rounded-2xl bg-forest px-4 py-3 text-paper sm:max-w-md";
  const BUBBLE_OTHER = "max-w-[85%] rounded-2xl border border-line bg-paper-raised px-4 py-3 text-ink sm:max-w-md";
  const META = "flex items-baseline justify-between gap-3 text-xs";
  const TIME_OWN = "text-paper/80";
  const TIME_OTHER = "text-muted";
  const BODY = "mt-1 whitespace-pre-wrap break-words text-sm";

  const OFFLINE = "Live updates are off. Messages still send; refresh to see new replies.";

  const setStatus = (text) => {
    status.textContent = text;
  };

  const scrollToNewest = () => {
    log.scrollTop = log.scrollHeight;
  };

  // Treat message content and username as text, not markup - see F-11 in
  // blueprint/context/findings.md.
  const appendMessage = (text, sender) => {
    const own = sender === username;

    const row = document.createElement("div");
    row.className = own ? ROW_OWN : ROW_OTHER;

    const bubble = document.createElement("div");
    bubble.className = own ? BUBBLE_OWN : BUBBLE_OTHER;

    const meta = document.createElement("div");
    meta.className = META;

    const name = document.createElement("p");
    name.className = "font-semibold";
    name.textContent = own ? "You" : sender;

    const time = document.createElement("time");
    time.className = own ? TIME_OWN : TIME_OTHER;
    time.dateTime = new Date().toISOString();
    time.textContent = "Just now";

    const body = document.createElement("p");
    body.className = BODY;
    body.textContent = text;

    meta.append(name, time);
    bubble.append(meta, body);
    row.append(bubble);

    log.querySelector("[data-chat-empty]")?.remove();
    log.append(row);
    scrollToNewest();
  };

  scrollToNewest();

  const scheme = window.location.protocol === "https:" ? "wss" : "ws";
  let socket = null;
  try {
    socket = new WebSocket(
      `${scheme}://${window.location.host}/ws/chat/${encodeURIComponent(conversationId)}/`
    );
  } catch {
    setStatus(OFFLINE);
  }

  if (socket) {
    socket.addEventListener("open", () => setStatus("Live"));
    socket.addEventListener("close", () => setStatus(OFFLINE));
    socket.addEventListener("error", () => setStatus(OFFLINE));
    socket.addEventListener("message", (event) => {
      let data;
      try {
        data = JSON.parse(event.data);
      } catch {
        return;
      }
      if (typeof data.message !== "string" || typeof data.created_by !== "string") return;
      appendMessage(data.message, data.created_by);
    });
  }

  // With an open socket the message goes over it; otherwise the form falls
  // back to its normal POST.
  form.addEventListener("submit", (event) => {
    const text = input.value.trim();
    if (!text) {
      event.preventDefault();
      return;
    }
    if (!socket || socket.readyState !== WebSocket.OPEN) return;

    event.preventDefault();
    socket.send(JSON.stringify({ message: text }));
    input.value = "";
    input.focus();
  });

  input.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    form.requestSubmit();
  });
})();
