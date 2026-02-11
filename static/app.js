async function refresh() {
  try {
    const res = await fetch("/api/status", { cache: "no-store" });
    if (!res.ok) return;
    const data = await res.json();

    const nagao = document.getElementById("nagaoNext");
    const kuzuha = document.getElementById("kuzuhaNext");
    const nagaoRemain = document.getElementById("nagaoRemain");
    const kuzuhaRemain = document.getElementById("kuzuhaRemain");
    const now = document.getElementById("currentTime");

    const nagaoNext = data?.nagao?.next ?? "--:--";
    const kuzuhaNext = data?.kuzuha?.next ?? "--:--";
    const nagaoMin = data?.nagao?.remaining_min;
    const kuzuhaMin = data?.kuzuha?.remaining_min;

    if (nagao) nagao.textContent = nagaoNext;
    if (kuzuha) kuzuha.textContent = kuzuhaNext;

    if (nagaoRemain) {
      nagaoRemain.textContent =
        typeof nagaoMin === "number" ? `あと${nagaoMin}分` : "---";
    }
    if (kuzuhaRemain) {
      kuzuhaRemain.textContent =
        typeof kuzuhaMin === "number" ? `あと${kuzuhaMin}分` : "---";
    }

    const nagaoUrgent =
      typeof nagaoMin === "number" && nagaoMin >= 0 && nagaoMin <= 10;
    const kuzuhaUrgent =
      typeof kuzuhaMin === "number" && kuzuhaMin >= 0 && kuzuhaMin <= 10;

    if (nagao) nagao.classList.toggle("urgent", nagaoUrgent);
    if (nagaoRemain) nagaoRemain.classList.toggle("urgent", nagaoUrgent);
    if (kuzuha) kuzuha.classList.toggle("urgent", kuzuhaUrgent);
    if (kuzuhaRemain) kuzuhaRemain.classList.toggle("urgent", kuzuhaUrgent);

    // 残り5分になったときに音声案内（Web Speech API）を実行
    if (window.busBoardSpeech && typeof window.busBoardSpeech.speak === "function") {
      const nagaoTitleEl = document.querySelector("#nagaoPanel .panel__title");
      const kuzuhaTitleEl = document.querySelector("#kuzuhaPanel .panel__title");
      const nagaoLabel = nagaoTitleEl?.textContent?.trim() || "長尾駅";
      const kuzuhaLabel = kuzuhaTitleEl?.textContent?.trim() || "樟葉駅";

      window.busBoardSpeech.speak("nagao", nagaoLabel, nagaoNext, nagaoMin);
      window.busBoardSpeech.speak("kuzuha", kuzuhaLabel, kuzuhaNext, kuzuhaMin);
    }

    if (now) now.textContent = data?.current_time ?? "--:--";
  } catch (_) {
    // オフライン/一時エラー時は何もしない
  }
}

const refreshMs = window.__BUS_BOARD__?.refreshMs ?? 15000;
refresh();
setInterval(refresh, refreshMs);

