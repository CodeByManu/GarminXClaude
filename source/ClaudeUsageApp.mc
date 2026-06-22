import Toybox.Application;
import Toybox.Background;
import Toybox.Lang;
import Toybox.System;
import Toybox.Time;
import Toybox.WatchUi;

// La anotacion (:background) marca esta clase para que el compilador la incluya
// en el "scope" de background. La app vive en AMBOS contextos (foreground UI y
// el proceso de background service), por eso se anota a nivel de clase.
(:background)
class ClaudeUsageApp extends Application.AppBase {

    // Clave unica en Application.Storage. La vista la lee, el callback de
    // background la escribe. Es el unico canal entre los dos procesos.
    public static const STORAGE_PERCENT = "percent";

    function initialize() {
        AppBase.initialize();
    }

    function onStart(state as Dictionary?) as Void {
    }

    function onStop(state as Dictionary?) as Void {
    }

    // Vista principal del watch face (contexto foreground).
    function getInitialView() as [WatchUi.Views] or [WatchUi.Views, WatchUi.InputDelegates] {
        scheduleBackground();
        return [ new ClaudeUsageView() ];
    }

    // Connect IQ llama a esto cuando necesita lanzar el background service.
    // Devolvemos nuestro delegate, que hara la web request.
    function getServiceDelegate() as [System.ServiceDelegate] {
        return [ new BackgroundServiceDelegate() ];
    }

    // Se invoca en el contexto FOREGROUND cuando el background service
    // termina con Background.exit(valor). 'data' es exactamente ese valor.
    function onBackgroundData(data as Application.PersistableType) as Void {
        if (data != null) {
            Application.Storage.setValue(STORAGE_PERCENT, data);
        }
        // Volvemos a programar el siguiente disparo y pedimos un redibujado
        // para que el numero nuevo aparezca de inmediato.
        scheduleBackground();
        WatchUi.requestUpdate();
    }

    // Programa el evento temporal cada 5 minutos (300 s es el MINIMO que
    // permite Garmin; valores menores lanzan excepcion). Pasar un
    // Time.Duration registra un evento REPETITIVO en ese intervalo.
    function scheduleBackground() as Void {
        if (Toybox has :Background) {
            var fiveMinutes = new Time.Duration(5 * 60);
            try {
                Background.registerForTemporalEvent(fiveMinutes);
            } catch (e instanceof Background.InvalidBackgroundTimeException) {
                // Demasiado pronto desde el ultimo registro: lo ignoramos,
                // el sistema ya tiene un evento pendiente.
            }
        }
    }
}
