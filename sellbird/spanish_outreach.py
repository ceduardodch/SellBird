"""Spanish outreach for a campaign whose search language is Spanish.

English campaigns are unchanged. A campaign infers Spanish when its geography
is Ecuador and ``icp.language`` is blank (see ``search_locale``), or when
``icp.language`` is ``es``. The cloud angle comes from the homepage signals
collected in phase 1. The samples below are the shape the writer is told to
follow. They are not a live model call.
"""

from __future__ import annotations

from sellbird.search_locale import search_locale

# Order matters: Datadog is the most specific partner angle. Two or more of
# the big clouds is multicloud. A single cloud is that cloud. No cloud host
# on the public site is a migration conversation.
ANGLES = ("datadog", "multicloud", "aws", "azure", "gcp", "no_cloud", "generic")

_CLOUD = ("AWS", "Azure", "Google Cloud")


def uses_spanish(config) -> bool:
    """True when this campaign's search language is Spanish."""
    return search_locale(config).language == "es"


def cloud_angle(signals: dict | None) -> str:
    """Which Spanish angle the signals support.

    ``signals`` maps a signal code to its numeric value (1 means present).
    Missing keys are treated as unknown, not as a no.
    """
    signals = signals or {}
    if signals.get("ON_DATADOG") == 1:
        return "datadog"
    present = [name for name in _CLOUD if signals.get(_code(name)) == 1]
    if len(present) >= 2:
        return "multicloud"
    if present == ["AWS"]:
        return "aws"
    if present == ["Azure"]:
        return "azure"
    if present == ["Google Cloud"]:
        return "gcp"
    if signals.get("NO_CLOUD") == 1:
        return "no_cloud"
    return "generic"


def _code(vendor: str) -> str:
    return {"AWS": "ON_AWS", "Azure": "ON_AZURE", "Google Cloud": "ON_GCP"}[vendor]


def angle_instruction(angle: str) -> str:
    """One plain instruction, in Spanish, for the writer. No hype."""
    text = {
        "no_cloud": (
            "El sitio publico no muestra AWS, Azure, Google Cloud ni Datadog. "
            "El angulo es migracion y modernizacion hacia AWS: decir que vio eso "
            "en el sitio, que mantener servidores propios suele costar mas de lo "
            "que parece, y ofrecer una llamada de 20 minutos para ver si conviene mover cargas."
        ),
        "aws": (
            "La empresa ya esta en AWS. El angulo es optimizacion de costos y una "
            "revision Well-Architected, y mencionar Datadog solo como visibilidad "
            "del gasto. Una llamada de 20 minutos, nada mas."
        ),
        "azure": (
            "La empresa muestra Azure. El angulo es licenciamiento de Microsoft "
            "y Azure, o convivir con otra nube si ya tienen algo mas. Una llamada de 20 minutos."
        ),
        "gcp": (
            "La empresa muestra Google Cloud. El angulo es multicloud o el lugar "
            "de Microsoft junto a esa nube. Una llamada de 20 minutos."
        ),
        "datadog": (
            "El sitio carga Datadog. El angulo es soporte de un partner de Datadog: "
            "la cuenta ya existe y alguien puede operarla con ellos. Una llamada de 20 minutos."
        ),
        "multicloud": (
            "Hay mas de una nube en el sitio. El angulo es ordenar ese conjunto "
            "(costo, licencias de Microsoft, observabilidad) sin proponer un reemplazo total. "
            "Una llamada de 20 minutos."
        ),
        "generic": (
            "No hay una senal de nube confirmada. No invente el proveedor. "
            "Pregunte, en una llamada de 20 minutos, como tienen hoy la operacion."
        ),
    }
    return text.get(angle, text["generic"])


def sample_email(angle: str) -> dict:
    """A short Spanish email for this angle. Usted, one question, no hype.

    The names are fictional and exist so a test can show the shape. The writer
    must use the prospect's real name from the facts, not these."""
    samples = {
        "no_cloud": {
            "subject": "modernizar la infraestructura",
            "body": (
                "Estimada Ana,\n\n"
                "El sitio de Andes Hosting no muestra un proveedor de nube. "
                "Eso suele dejar la operacion en servidores que cuestan mas de mantener que de mover.\n\n"
                "Soy Alex, de Nubelar. Ayudamos a pasar cargas a AWS con un plan concreto.\n\n"
                "Le parece una llamada de 20 minutos esta semana para ver si conviene?"
            ),
        },
        "aws": {
            "subject": "costos en aws",
            "body": (
                "Estimado Luis,\n\n"
                "Andes Hosting ya aparece en AWS. En cuentas de este tamano el gasto "
                "suele quedar en instancias que nadie volvio a mirar.\n\n"
                "Puedo revisar con usted, en una llamada de 20 minutos, donde se iria "
                "el ahorro y si Datadog les daria visibilidad de ese gasto.\n\n"
                "Le parece?"
            ),
        },
        "azure": {
            "subject": "azure y microsoft 365",
            "body": (
                "Estimada Ana,\n\n"
                "El sitio de Andes Hosting muestra Azure. El licenciamiento de Microsoft "
                "y lo que corre en esa nube casi nunca se miran juntos.\n\n"
                "Soy Alex, de Nubelar. En una llamada de 20 minutos puedo decirle "
                "si el contrato y la cuenta estan alineados.\n\n"
                "Le parece esta semana?"
            ),
        },
        "gcp": {
            "subject": "google cloud y el resto",
            "body": (
                "Estimado Luis,\n\n"
                "Andes Hosting muestra Google Cloud. Muchas empresas en Ecuador "
                "terminan con Microsoft al lado y nadie mira las dos cuentas juntas.\n\n"
                "Le propongo una llamada de 20 minutos para ver si ese es su caso "
                "y que haria falta ordenar.\n\n"
                "Le parece?"
            ),
        },
        "datadog": {
            "subject": "su cuenta de datadog",
            "body": (
                "Estimada Ana,\n\n"
                "El sitio de Andes Hosting carga Datadog. Tener el agente no es lo mismo "
                "que tener a alguien que opere la cuenta con usted.\n\n"
                "Soy Alex, de Nubelar, partner de Datadog. Una llamada de 20 minutos "
                "alcanza para ver si les sirve ese apoyo.\n\n"
                "Le parece?"
            ),
        },
        "multicloud": {
            "subject": "mas de una nube",
            "body": (
                "Estimado Luis,\n\n"
                "El sitio de Andes Hosting muestra mas de una nube. El costo y las "
                "licencias se dispersan cuando nadie mira el conjunto.\n\n"
                "En una llamada de 20 minutos puedo decirle por donde empezaria, "
                "sin proponer tirar lo que ya tienen.\n\n"
                "Le parece?"
            ),
        },
        "generic": {
            "subject": "su operacion en la nube",
            "body": (
                "Estimada Ana,\n\n"
                "No vi en el sitio de Andes Hosting con que nube trabajan hoy, "
                "asi que no voy a suponerlo.\n\n"
                "Soy Alex, de Nubelar. Si le sirve, en una llamada de 20 minutos "
                "vemos como tienen la operacion y si hay algo concreto que hacer.\n\n"
                "Le parece?"
            ),
        },
    }
    return dict(samples.get(angle, samples["generic"]))


def follow_up(angle: str, step: int) -> str:
    """A short Spanish follow-up. Step 2 adds one new point. Step 3 closes."""
    if step <= 1:
        return sample_email(angle)["body"]
    if step == 2:
        return (
            "Estimada Ana,\n\n"
            "Le escribo por otro motivo: en la primera pasada no mencione el tiempo "
            "que se va en cuentas que nadie revisa.\n\n"
            "Sigue en pie la llamada de 20 minutos, si le sirve."
        )
    return (
        "Estimada Ana,\n\n"
        "Cierro el tema por aqui. Si mas adelante quiere esa llamada de 20 minutos, "
        "con gusto la coordinamos."
    )


def language_block(angle: str) -> str:
    """Appended to the writer prompt. It wins over English skills."""
    sample = sample_email(angle)
    return (
        "\n\nIDIOMA Y FORMA (obligatorio, por encima de cualquier texto en ingles "
        "de las skills):\n"
        "- Escriba en espanol de Ecuador, tono profesional neutro, siempre de usted. "
        "Nunca tutee. Nunca use voseo.\n"
        "- Correo corto. Sin signos de exclamacion. Sin raya ni guion entre palabras.\n"
        "- Una sola pregunta, y es una llamada de 20 minutos. Nada de hipérbole, "
        "nada de 'revolucionario', nada de listas.\n"
        "- No invente datos de la empresa. El angulo sale de los hechos.\n"
        f"- ANGULO: {angle_instruction(angle)}\n"
        "- El ejemplo marca la forma. Cambie el nombre y la empresa por los de los hechos. "
        "No copie Andes Hosting ni Ana si los hechos dicen otra cosa.\n"
        f"Ejemplo de asunto: {sample['subject']}\n"
        "Ejemplo de cuerpo:\n"
        f"{sample['body']}\n"
        "- Los seguimientos, si los pide, siguen en espanol y de usted. "
        "El segundo trae un punto nuevo. El ultimo cierra en una o dos frases "
        "y deja la llamada de 20 minutos abierta. Sin culpa."
    )
