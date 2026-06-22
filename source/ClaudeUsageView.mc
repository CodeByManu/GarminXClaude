import Toybox.Application;
import Toybox.Graphics;
import Toybox.Lang;
import Toybox.System;
import Toybox.WatchUi;

// El watch face en si. NO tiene anotacion (:background): vive solo en el
// contexto foreground y nunca toca la red. Solo dibuja lo que encuentra
// en Application.Storage.
class ClaudeUsageView extends WatchUi.WatchFace {

    function initialize() {
        WatchFace.initialize();
    }

    function onLayout(dc as Graphics.Dc) as Void {
    }

    function onShow() as Void {
    }

    // Se llama una vez por minuto en modo low-power, o cada segundo cuando
    // el reloj esta "despierto". Aqui solo leemos Storage y pintamos.
    function onUpdate(dc as Graphics.Dc) as Void {
        var width = dc.getWidth();
        var height = dc.getHeight();

        // Fondo negro (ahorra bateria en pantallas y da buen contraste).
        dc.setColor(Graphics.COLOR_BLACK, Graphics.COLOR_BLACK);
        dc.clear();

        drawTime(dc, width, height);
        drawPercent(dc, width, height);
        drawCaption(dc, width, height);
    }

    // Hora arriba, formato 24h HH:MM.
    private function drawTime(dc as Graphics.Dc, width as Number, height as Number) as Void {
        var clockTime = System.getClockTime();
        var timeStr = Lang.format("$1$:$2$", [
            clockTime.hour.format("%02d"),
            clockTime.min.format("%02d")
        ]);
        dc.setColor(Graphics.COLOR_LT_GRAY, Graphics.COLOR_TRANSPARENT);
        dc.drawText(
            width / 2, height * 0.16,
            Graphics.FONT_MEDIUM, timeStr,
            Graphics.TEXT_JUSTIFY_CENTER
        );
    }

    // El numero grande al centro: porcentaje de uso del plan.
    private function drawPercent(dc as Graphics.Dc, width as Number, height as Number) as Void {
        var percent = Application.Storage.getValue(ClaudeUsageApp.STORAGE_PERCENT);
        var percentStr;
        if (percent == null) {
            // Aun no hay dato del background (primer arranque o sin red).
            percentStr = "--";
        } else {
            percentStr = percent.toString() + "%";
        }
        dc.setColor(Graphics.COLOR_WHITE, Graphics.COLOR_TRANSPARENT);
        dc.drawText(
            width / 2, height / 2,
            Graphics.FONT_NUMBER_THAI_HOT, percentStr,
            Graphics.TEXT_JUSTIFY_CENTER | Graphics.TEXT_JUSTIFY_VCENTER
        );
    }

    // Caption "CLAUDE" abajo.
    private function drawCaption(dc as Graphics.Dc, width as Number, height as Number) as Void {
        dc.setColor(0xD97757, Graphics.COLOR_TRANSPARENT); // naranja "Claude"
        dc.drawText(
            width / 2, height * 0.78,
            Graphics.FONT_SMALL, "CLAUDE",
            Graphics.TEXT_JUSTIFY_CENTER
        );
    }

    function onHide() as Void {
    }

    function onExitSleep() as Void {
    }

    function onEnterSleep() as Void {
    }
}
