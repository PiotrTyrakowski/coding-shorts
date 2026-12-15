(() => {
  const localKey = "reels:device:" + location.pathname;
  const randomId = () => Array.from(crypto.getRandomValues(new Uint8Array(16)),
    b => b.toString(16).padStart(2, "0")).join("");
  const invite = /^#pair=([0-9a-f]{64})$/.exec(location.hash)?.[1];
  let key;
  try { key = localStorage.getItem(localKey); } catch {}
  window.reelsPaired = () => !!key;
  async function request(action, data, secret) {
    const body = JSON.stringify({...data, time: Math.floor(Date.now()/1000)});
    const signature = sha256.hmac(secret, action + "\n" + body);
    const response = await fetch(action, {
      method: "POST", redirect: "error", credentials: "omit", body,
      headers: {"Content-Type": "application/json", "X-Reels-Signature": signature}
    });
    const result = await response.json();
    if (!response.ok) {
      if (response.status === 403 && action === "follow-up") {
        key = null;
        localStorage.removeItem(localKey);
      }
      throw new Error(result.error || "Check the connection to your Mac.");
    }
    return result;
  }
  window.pairedSend = async (data, notify) => {
    if (!key) throw new Error("Scan the pairing QR code on your Mac to reply.");
    let state = await request("follow-up", data, key);
    for (let n = 0; state.pending && n < 60; n++) {
      notify?.(state.message);
      await new Promise(resolve => setTimeout(resolve, n < 8 ? 1000 : 5000));
      state = await request("status", {id: data.id}, key);
    }
    if (state.pending) throw new Error("Still waiting. Check the original session on your Mac.");
    return state;
  };
  if (!invite) return;
  history.replaceState(null, "", location.pathname);
  addEventListener("DOMContentLoaded", async () => {
    const note = document.createElement("div");
    note.setAttribute("role", "status");
    note.style.cssText = "position:fixed;top:calc(76px + env(safe-area-inset-top));left:50%;transform:translateX(-50%);z-index:20;padding:12px 18px;border-radius:20px;text-align:center;background:#17171bf5;width:max-content;max-width:80%;color:white;font-size:14px";
    note.textContent = "Pairing with your Mac…";
    document.body.append(note);
    try {
      const id = randomId();
      const next = sha256.hmac(invite, "device\n" + id);
      localStorage.setItem(localKey + ":pending", next);
      try {
        await request("pair", {id}, invite);
      } catch (error) {
        if (!(error instanceof TypeError)) throw error;
        throw new Error("Couldn’t confirm pairing. Create a new pairing QR on your Mac.");
      }
      localStorage.setItem(localKey, next);
      key = next;
      note.textContent = "Phone paired";
    } catch (error) {
      note.textContent = error.message || "Pairing failed. Check Safari storage and try again.";
    } finally {
      try { localStorage.removeItem(localKey + ":pending"); } catch {}
      setTimeout(() => note.remove(), 6000);
    }
  });
})();
