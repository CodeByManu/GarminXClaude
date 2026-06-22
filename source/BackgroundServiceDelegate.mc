import Toybox.Application;
import Toybox.Background;
import Toybox.Communications;
import Toybox.Lang;
import Toybox.System;

// Este delegate corre en el proceso de BACKGROUND, el unico contexto de un
// watch face que puede hacer red. Tiene un presupuesto de tiempo/CPU muy
// pequeño: una sola request y salimos.
(:background)
class BackgroundServiceDelegate extends System.ServiceDelegate {

    function initialize() {
        System.ServiceDelegate.initialize();
    }

    // Disparado por el evento temporal de 5 minutos.
    function onTemporalEvent() as Void {
        // La URL del proxy viene de properties.xml, editable desde Garmin
        // Connect mobile SIN recompilar. Nunca hay credenciales aqui:
        // la cookie vive solo en el proxy.
        var url = Application.Properties.getValue("proxyUrl");

        if (url == null || (url instanceof String && url.equals(""))) {
            // Sin URL configurada no hay nada que pedir.
            Background.exit(null);
            return;
        }

        var options = {
            :method => Communications.HTTP_REQUEST_METHOD_GET,
            :headers => {
                "Accept" => "application/json"
            },
            :responseType => Communications.HTTP_RESPONSE_CONTENT_TYPE_JSON
        };

        // Pasamos null como params (es GET). El callback recibira el JSON ya
        // parseado a Dictionary por el responseType de arriba.
        Communications.makeWebRequest(url, null, options, method(:onReceive));
    }

    // Callback de la web request. Aqui SI llamamos Background.exit con el valor
    // final (un Number 0..100) o null si algo fallo.
    function onReceive(responseCode as Number, data as Dictionary or String or Null) as Void {
        if (responseCode == 200 && data instanceof Dictionary) {
            var percent = data.get("percent");
            if (percent != null) {
                // Background.exit solo acepta tipos "PropertyValue"
                // (Number, String, Boolean, etc.). percent es un Number.
                Background.exit(percent);
                return;
            }
        }
        // Cualquier fallo (sin red, !=200, JSON inesperado): salimos sin dato.
        // La vista conservara el ultimo valor que ya tuviera en Storage.
        Background.exit(null);
    }
}
