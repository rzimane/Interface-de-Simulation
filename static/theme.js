/* Thème clair / sombre posé AVANT l'affichage (chargé dans <head>, de façon bloquante) pour éviter un flash.
   Fichier séparé plutôt que script en ligne : la politique de sécurité (CSP) n'autorise que les scripts du site. */
(function(){try{var t=localStorage.getItem("capasim-theme");if(t!=="light"&&t!=="dark")t=(window.matchMedia&&matchMedia("(prefers-color-scheme: dark)").matches)?"dark":"light";document.documentElement.setAttribute("data-theme",t);}catch(e){document.documentElement.setAttribute("data-theme","light");}})();
