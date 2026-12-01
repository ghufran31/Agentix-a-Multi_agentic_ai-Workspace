export function workspaceSocketUrl(base, origin) {
  const url = new URL("/ws/chat/", new URL(base || origin, origin))
  url.protocol = ["https:", "wss:"].includes(url.protocol) ? "wss:" : "ws:"
  return url.href
}

export function connectWorkspaceSocket({
  url, conversationId, getToken, renewSession, onEvent, onStatus,
  WebSocketImpl = WebSocket, heartbeatMs = 15000,
}) {
  let socket
  let cursor = 0
  let attempts = 0
  let stopped = false
  let retry
  let heartbeat
  let lastSeen

  function connect() {
    if (stopped) return
    onStatus(attempts ? "reconnecting" : "connecting")
    const token = getToken()
    if (!token) {
      onStatus("unauthorized")
      return
    }
    const current = new WebSocketImpl(url)
    socket = current
    let subscribed = false
    const send = (frame) => {
      if (!stopped && current.readyState === 1) current.send(JSON.stringify(frame))
    }
    lastSeen = Date.now()
    heartbeat = setInterval(() => {
      if (Date.now() - lastSeen > heartbeatMs * 2) current.close()
      else if (subscribed) {
        send({ type: "ping" })
        send({ type: "replay" })
      }
    }, heartbeatMs)
    current.onopen = () => send({ type: "authenticate", access_token: token })
    current.onmessage = ({ data }) => {
      if (stopped) return
      let event
      try {
        event = JSON.parse(data)
      } catch {
        return
      }
      if (!event || typeof event.event_type !== "string") return
      lastSeen = Date.now()
      switch (event.event_type) {
        case "chat.ready":
          send({ type: "subscribe", conversation_id: conversationId, after_event_id: cursor, ack_replay: true })
          return
        case "chat.subscribed":
          subscribed = true
          onStatus("restoring")
          return
        case "chat.replay_complete":
          if (!subscribed || event.conversation_id !== conversationId) return
          attempts = 0
          onStatus("connected")
          return
        case "chat.replay_more":
          send({ type: "replay" })
          return
        case "chat.error":
          onStatus("unavailable")
          shutdown()
          return
      }
      if (event.conversation_id !== conversationId || !Number.isSafeInteger(event.event_id)
          || event.event_id <= cursor || !event.run_id) return
      onEvent(event)
      cursor = event.event_id
    }
    current.onclose = async ({ code }) => {
      clearInterval(heartbeat)
      if (stopped) return
      if (code === 4403) {
        onStatus("unavailable")
        return
      }
      onStatus("reconnecting")
      if (code === 4401) {
        try {
          await renewSession()
        } catch (error) {
          if ([401, 403].includes(error.response?.status) || !getToken()) {
            if (!stopped) onStatus("unauthorized")
            return
          }
        }
      }
      if (!stopped) retry = setTimeout(connect, Math.min(15000, 500 * 2 ** Math.min(attempts++, 5)))
    }
  }

  function shutdown() {
    stopped = true
    clearTimeout(retry)
    clearInterval(heartbeat)
    socket?.close()
  }

  connect()
  return shutdown
}
