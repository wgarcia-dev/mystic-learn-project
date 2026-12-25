(() => {
  function mountVideos() {
    document.querySelectorAll("video").forEach((video) => {
      if (video.dataset.playerMounted) return;
      video.dataset.playerMounted = "true";
      video.setAttribute("controlsList", "nodownload noremoteplayback");
      video.addEventListener("contextmenu", (event) => event.preventDefault());
      if (!window.Plyr) return;
      new window.Plyr(video, {
        iconUrl: document.querySelector("[data-video-icon-url]")?.dataset.videoIconUrl,
        controls: [
          "play-large",
          "rewind",
          "play",
          "fast-forward",
          "progress",
          "current-time",
          "duration",
          "mute",
          "volume",
          "settings",
          "fullscreen",
        ],
        settings: ["speed"],
        seekTime: 10,
        disableContextMenu: true,
        storage: { enabled: false },
        i18n: {
          play: "Reproducir",
          pause: "Pausar",
          rewind: "Retroceder {seektime} segundos",
          fastForward: "Adelantar {seektime} segundos",
          seek: "Posición",
          currentTime: "Tiempo actual",
          duration: "Duración",
          volume: "Volumen",
          mute: "Silenciar",
          unmute: "Activar sonido",
          settings: "Ajustes",
          speed: "Velocidad",
          normal: "Normal",
          enterFullscreen: "Pantalla completa",
          exitFullscreen: "Salir de pantalla completa",
        },
      });
    });
  }
  mountVideos();
  document.addEventListener("video:mount", mountVideos);
})();
