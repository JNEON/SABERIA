"""Inserta 60 preguntas nuevas (10 por categoría) en la base de datos de SABERIA."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from sqlalchemy import select

from saberia.config.settings import load_settings
from saberia.persistence.database import create_engine_from_settings, create_session_factory
from saberia.persistence.models.academic import Category, Competency, Topic
from saberia.persistence.models.questions import (
    Question,
    QuestionOption,
    QuestionPackage,
    QuestionSource,
)

# (cat_code, cat_name, sort_order, topic_code, topic_name, comp_code, comp_name)
TAXONOMY: list[tuple[str, str, int, str, str, str, str]] = [
    ("MAT", "Matemáticas", 1, "MAT_NUM", "Números y lógica", "MAT_C1", "Razonamiento numérico"),
    ("SCI", "Ciencias", 2, "SCI_NAT", "Ciencias naturales", "SCI_C1", "Exploración científica"),
    ("HIS", "Historia", 3, "HIS_UNI", "Historia universal", "HIS_C1", "Comprensión histórica"),
    ("GEO", "Geografía", 4, "GEO_MUN", "Geografía del mundo", "GEO_C1", "Ubicación espacial"),
    ("LEN", "Lenguaje", 5, "LEN_COM", "Lengua y literatura", "LEN_C1", "Comprensión lectora"),
    ("ART", "Arte y Cultura", 6, "ART_GEN", "Expresión artística", "ART_C1", "Apreciación cultural"),
]

# 60 preguntas nuevas (10 por categoría)
# (cat_code, age_min, age_max, difficulty, prompt, options, correct_idx, explanation)
EXTRA_QUESTIONS: list[tuple[str, int, int, int, str, list[str], int, str]] = [
    # ==================== MATEMÁTICAS (10) ====================
    (
        "MAT", 4, 9, 1,
        "Si tienes 10 galletas y te comes 4, ¿cuántas galletas te quedan?",
        ["5 galletas", "6 galletas", "7 galletas", "4 galletas"],
        1,
        "Al restar 10 - 4 quedan 6 galletas.",
    ),
    (
        "MAT", 4, 12, 1,
        "¿Qué número sigue en la secuencia: 2, 4, 6, 8, ...?",
        ["9", "10", "11", "12"],
        1,
        "La secuencia avanza sumando de 2 en 2, por lo que después del 8 sigue el 10.",
    ),
    (
        "MAT", 7, 99, 2,
        "¿Cuánto es la mitad de 84?",
        ["41", "42", "44", "38"],
        1,
        "Dividir 84 entre 2 da como resultado 42.",
    ),
    (
        "MAT", 7, 99, 2,
        "¿Cuántos centímetros hay en 3 metros?",
        ["30 cm", "300 cm", "3.000 cm", "150 cm"],
        1,
        "Cada metro equivale a 100 centímetros, así que 3 × 100 = 300 cm.",
    ),
    (
        "MAT", 10, 99, 2,
        "¿Cuál es el perímetro de un cuadrado cuyos lados miden 7 cm cada uno?",
        ["14 cm", "21 cm", "28 cm", "49 cm"],
        2,
        "El perímetro de un cuadrado es la suma de sus 4 lados iguales: 7 × 4 = 28 cm.",
    ),
    (
        "MAT", 10, 99, 3,
        "¿Cuál es el 25 % de 200?",
        ["25", "40", "50", "75"],
        2,
        "El 25 % equivale a la cuarta parte; 200 dividido entre 4 es 50.",
    ),
    (
        "MAT", 10, 99, 3,
        "¿Cuál de los siguientes números es un número primo?",
        ["15", "21", "29", "33"],
        2,
        "El 29 solo tiene dos divisores exactos: el 1 y el mismo 29.",
    ),
    (
        "MAT", 13, 99, 4,
        "En un triángulo rectángulo con catetos de 3 cm y 4 cm, ¿cuánto mide la hipotenusa?",
        ["5 cm", "6 cm", "7 cm", "12 cm"],
        0,
        "Por el teorema de Pitágoras: √(3² + 4²) = √(9 + 16) = √25 = 5 cm.",
    ),
    (
        "MAT", 13, 99, 4,
        "¿Cuál es el valor de 2⁵?",
        ["10", "16", "32", "64"],
        2,
        "Multiplicar 2 por sí mismo cinco veces (2 × 2 × 2 × 2 × 2) equivale a 32.",
    ),
    (
        "MAT", 13, 99, 5,
        "¿Cuál es el resultado de log₁₀(1000)?",
        ["2", "3", "4", "10"],
        1,
        "Como 10³ = 1000, el logaritmo en base 10 de 1000 es 3.",
    ),

    # ==================== CIENCIAS (10) ====================
    (
        "SCI", 4, 9, 1,
        "¿Cuántas patas tiene una araña?",
        ["6 patas", "8 patas", "10 patas", "4 patas"],
        1,
        "Los arácnidos, como las arañas, se caracterizan por tener 8 patas.",
    ),
    (
        "SCI", 4, 12, 1,
        "¿Cuál es la estrella más cercana a la Tierra que nos da luz y calor?",
        ["La Luna", "El Sol", "Marte", "Sirio"],
        1,
        "El Sol es una estrella situada en el centro de nuestro sistema solar.",
    ),
    (
        "SCI", 7, 99, 2,
        "¿Cómo se llama el cambio de estado cuando un sólido pasa directamente a gas sin ser líquido?",
        ["Condensación", "Sublimación", "Fusión", "Solidificación"],
        1,
        "La sublimación ocurre cuando una sustancia pasa de sólido a gaseoso, como el hielo seco.",
    ),
    (
        "SCI", 7, 99, 2,
        "¿Qué gas absorben principalmente las plantas del aire durante la fotosíntesis?",
        ["Oxígeno", "Dióxido de carbono", "Helio", "Metano"],
        1,
        "Las plantas captan dióxido de carbono (CO₂) y liberan oxígeno al ambiente.",
    ),
    (
        "SCI", 10, 99, 2,
        "¿Cuál es el hueso más largo del cuerpo humano?",
        ["Húmero", "Fémur", "Tibia", "Radio"],
        1,
        "El fémur, ubicado en el muslo, es el hueso más largo y resistente del esqueleto humano.",
    ),
    (
        "SCI", 10, 99, 3,
        "¿Qué instrumento se utiliza para medir la presión atmosférica?",
        ["Termómetro", "Barómetro", "Anemómetro", "Higrómetro"],
        1,
        "El barómetro mide la presión que ejerce la atmósfera sobre la superficie terrestre.",
    ),
    (
        "SCI", 10, 99, 3,
        "¿Qué tipo de células sanguíneas defienden al organismo contra infecciones?",
        ["Glóbulos rojos", "Glóbulos blancos", "Plaquetas", "Neuronas"],
        1,
        "Los leucocitos o glóbulos blancos forman parte esencial del sistema inmunitario.",
    ),
    (
        "SCI", 13, 99, 4,
        "¿Cuál es la unidad de medida de la fuerza en el Sistema Internacional?",
        ["Julio (J)", "Newton (N)", "Vatio (W)", "Pascal (Pa)"],
        1,
        "El newton (N) mide la fuerza y equivale a 1 kg·m/s².",
    ),
    (
        "SCI", 13, 99, 4,
        "¿Qué científico formuló las tres leyes fundamentales del movimiento clásico?",
        ["Albert Einstein", "Isaac Newton", "Galileo Galilei", "Nikola Tesla"],
        1,
        "Isaac Newton publicó sus leyes del movimiento y la gravitación universal en 1687.",
    ),
    (
        "SCI", 13, 99, 5,
        "¿Cómo se denomina el proceso de división celular que produce gametos con la mitad de cromosomas?",
        ["Mitosis", "Meiosis", "Fisión binaria", "Gemación"],
        1,
        "La meiosis reduce a la mitad el número cromosómico para formar células sexuales.",
    ),

    # ==================== HISTORIA (10) ====================
    (
        "HIS", 4, 9, 1,
        "¿Qué medio de transporte usaban los antiguos exploradores para cruzar los océanos antes de los aviones?",
        ["Submarinos nucleares", "Barcos de vela", "Cohetes espaciales", "Trenes eléctricos"],
        1,
        "Los barcos impulsados por velas permitieron navegar grandes distancias marítimas.",
    ),
    (
        "HIS", 4, 12, 1,
        "¿En qué país nació la democracia en la Antigüedad?",
        ["Egipto", "Grecia", "China", "Japón"],
        1,
        "La democracia surgió en la ciudad-estado griega de Atenas en el siglo V a. C.",
    ),
    (
        "HIS", 7, 99, 2,
        "¿Qué gran muralla fue construida en Asia para proteger las fronteras del imperio?",
        ["Muralla de Adriano", "Gran Muralla China", "Muro de Berlín", "Muralla de Ávila"],
        1,
        "La Gran Muralla China se extendió a lo largo de miles de kilómetros en el norte de China.",
    ),
    (
        "HIS", 7, 99, 2,
        "¿Quién fue el primer ser humano en pisar la superficie de la Luna en 1969?",
        ["Yuri Gagarin", "Neil Armstrong", "Buzz Aldrin", "Michael Collins"],
        1,
        "Neil Armstrong descendió del módulo lunar Apolo 11 el 20 de julio de 1969.",
    ),
    (
        "HIS", 10, 99, 2,
        "¿Qué libertador lideró la independencia de varios países sudamericanos como Colombia y Venezuela?",
        ["José de San Martín", "Simón Bolívar", "Miguel Hidalgo", "Bernardo O'Higgins"],
        1,
        "Simón Bolívar encabezó las campañas emancipadoras en el norte de Sudamérica.",
    ),
    (
        "HIS", 10, 99, 3,
        "¿En qué ciudad italiana comenzó principalmente el movimiento cultural del Renacimiento?",
        ["Nápoles", "Florencia", "Turín", "Palermo"],
        1,
        "Florencia fue la cuna del Renacimiento gracias al mecenazgo artístico y científico.",
    ),
    (
        "HIS", 10, 99, 3,
        "¿Qué antigua ciudad romana quedó sepultada por la erupción del volcán Vesubio en el año 79 d. C.?",
        ["Cartago", "Pompeya", "Atenas", "Esparta"],
        1,
        "Las cenizas del Vesubio cubrieron Pompeya y conservaron sus calles y edificios.",
    ),
    (
        "HIS", 13, 99, 4,
        "¿En qué año se produjo la toma de la Bastilla, símbolo del inicio de la Revolución Francesa?",
        ["1776", "1789", "1810", "1848"],
        1,
        "El 14 de julio de 1789 el pueblo de París tomó la fortaleza de la Bastilla.",
    ),
    (
        "HIS", 13, 99, 4,
        "¿Qué sistema de escritura cuneiforme desarrollaron los antiguos sumerios?",
        ["Jeroglíficos en papiro", "Marcas en tablillas de arcilla", "Alfabeto cirílico", "Quipus de cuerdas"],
        1,
        "Los sumerios grababan signos en forma de cuña sobre tablillas de arcilla húmeda.",
    ),
    (
        "HIS", 13, 99, 5,
        "¿En qué año cayó el Muro de Berlín, marcando el fin simbólico de la Guerra Fría en Europa?",
        ["1985", "1989", "1991", "1994"],
        1,
        "El Muro de Berlín fue derribado el 9 de noviembre de 1989.",
    ),

    # ==================== GEOGRAFÍA (10) ====================
    (
        "GEO", 4, 9, 1,
        "¿Qué punto cardinal indica el lugar por donde sale el Sol cada mañana?",
        ["Norte", "Sur", "Este", "Oeste"],
        2,
        "El Sol aparece por el Este (oriente) y se oculta por el Oeste (occidente).",
    ),
    (
        "GEO", 4, 12, 1,
        "¿Cuál es el continente más frío del planeta, cubierto casi por completo de hielo?",
        ["Europa", "Antártida", "África", "Oceanía"],
        1,
        "La Antártida rodea el Polo Sur y registra las temperaturas más bajas de la Tierra.",
    ),
    (
        "GEO", 7, 99, 2,
        "¿Cuál es la capital de España?",
        ["Barcelona", "Madrid", "Sevilla", "Valencia"],
        1,
        "Madrid es la capital de España y se ubica en el centro de la península ibérica.",
    ),
    (
        "GEO", 7, 99, 2,
        "¿Qué línea imaginaria divide la Tierra en hemisferio norte y hemisferio sur?",
        ["Meridiano de Greenwich", "Línea del Ecuador", "Trópico de Cáncer", "Círculo Polar Ártico"],
        1,
        "El Ecuador terrestre es el paralelo 0° que divide el planeta en dos hemisferios.",
    ),
    (
        "GEO", 10, 99, 2,
        "¿Cuál es la montaña más alta del mundo sobre el nivel del mar?",
        ["Aconcagua", "Monte Everest", "Kilimanjaro", "Monte Blanco"],
        1,
        "El Monte Everest, en la cordillera del Himalaya, alcanza los 8.848 metros de altitud.",
    ),
    (
        "GEO", 10, 99, 3,
        "¿Qué país tiene la mayor superficie territorial del mundo?",
        ["Canadá", "China", "Rusia", "Estados Unidos"],
        2,
        "Rusia abarca más de 17 millones de km² entre Europa oriental y el norte de Asia.",
    ),
    (
        "GEO", 10, 99, 3,
        "¿Qué canal artificial conecta el océano Atlántico con el océano Pacífico en América Central?",
        ["Canal de Suez", "Canal de Panamá", "Canal de la Mancha", "Canal de Corinto"],
        1,
        "Inaugurado en 1914, el Canal de Panamá atraviesa el istmo de Panamá.",
    ),
    (
        "GEO", 13, 99, 4,
        "¿Cuál es la capital de Australia?",
        ["Sídney", "Melbourne", "Canberra", "Perth"],
        2,
        "Aunque Sídney y Melbourne son más pobladas, Canberra es la capital federal de Australia.",
    ),
    (
        "GEO", 13, 99, 4,
        "¿En qué país se encuentra el lago Titicaca junto con Perú?",
        ["Chile", "Bolivia", "Ecuador", "Argentina"],
        1,
        "El lago Titicaca, el lago navegable más alto del mundo, es compartido por Perú y Bolivia.",
    ),
    (
        "GEO", 13, 99, 5,
        "¿Qué mar interior sin salida al océano es el cuerpo de agua cerrado más extenso del mundo?",
        ["Mar Rojo", "Mar Caspio", "Mar Muerto", "Mar Báltico"],
        1,
        "El Mar Caspio, situado entre Europa y Asia, es la mayor cuenca endorreica del planeta.",
    ),

    # ==================== LENGUAJE (10) ====================
    (
        "LEN", 4, 9, 1,
        "¿Cuál es el antónimo (significado opuesto) de la palabra 'frío'?",
        ["Helado", "Caliente", "Húmedo", "Suave"],
        1,
        "'Caliente' expresa la temperatura opuesta a 'frío'.",
    ),
    (
        "LEN", 4, 12, 1,
        "¿Cuántas vocales tiene el alfabeto español?",
        ["4 vocales", "5 vocales", "6 vocales", "7 vocales"],
        1,
        "Las cinco vocales del español son a, e, i, o, u.",
    ),
    (
        "LEN", 7, 99, 2,
        "¿Qué signo de puntuación se escribe al principio y al final de una pregunta en español?",
        ["Comillas (« »)", "Signos de interrogación (¿ ?)", "Paréntesis ( )", "Guiones (— —)"],
        1,
        "En español es obligatorio abrir con '¿' y cerrar con '?' en las oraciones interrogativas.",
    ),
    (
        "LEN", 7, 99, 2,
        "¿Cómo se llaman las palabras que indican una acción, como 'correr', 'leer' o 'saltar'?",
        ["Adjetivos", "Verbos", "Artículos", "Pronombres"],
        1,
        "Los verbos expresan acciones, estados o procesos realizados por el sujeto.",
    ),
    (
        "LEN", 10, 99, 2,
        "¿Qué tipo de palabra describe cualidades del sustantivo, como 'alto', 'azul' o 'rápido'?",
        ["Adverbio", "Adjetivo", "Conjunción", "Interjección"],
        1,
        "El adjetivo acompaña al sustantivo para calificarlo o determinarlo.",
    ),
    (
        "LEN", 10, 99, 3,
        "¿Cómo se llama la palabra que se lee igual de izquierda a derecha que de derecha a izquierda, como 'reconocer'?",
        ["Acróstico", "Palíndromo", "Homófono", "Neologismo"],
        1,
        "Un palíndromo mantiene exactamente el mismo orden de letras en ambos sentidos.",
    ),
    (
        "LEN", 10, 99, 3,
        "¿Cuál es la sílaba tónica de la palabra 'canción'?",
        ["can", "ción", "ca", "nción"],
        1,
        "'Canción' es una palabra aguda cuya mayor fuerza de voz recae en la última sílaba: 'ción'.",
    ),
    (
        "LEN", 13, 99, 4,
        "¿Qué dramaturgo inglés escribió tragedias universales como 'Hamlet' y 'Romeo y Julieta'?",
        ["Charles Dickens", "William Shakespeare", "Oscar Wilde", "George Orwell"],
        1,
        "William Shakespeare es considerado el máximo referente de la literatura en lengua inglesa.",
    ),
    (
        "LEN", 13, 99, 4,
        "¿Qué recurso poético consiste en la repetición de sonidos semejantes al final de dos o más versos?",
        ["Metáfora", "Rima", "Anáfora", "Elipsis"],
        1,
        "La rima aporta musicalidad y ritmo al poema mediante la coincidencia acústica final.",
    ),
    (
        "LEN", 13, 99, 5,
        "¿Cómo se llama el estudio del origen y la evolución histórica de las palabras?",
        ["Sintaxis", "Etimología", "Fonética", "Morfología"],
        1,
        "La etimología investiga la procedencia y transformación de los vocablos a lo largo del tiempo.",
    ),

    # ==================== ARTE Y CULTURA (10) ====================
    (
        "ART", 4, 9, 1,
        "¿Qué herramienta usa principalmente un pintor para aplicar acuarela o témpera sobre un papel?",
        ["Un martillo", "Un pincel", "Una flauta", "Una regla"],
        1,
        "El pincel permite extender y mezclar los pigmentos sobre el lienzo o el papel.",
    ),
    (
        "ART", 4, 12, 1,
        "¿Cómo se llama el lugar donde se exhiben cuadros, esculturas y objetos históricos para el público?",
        ["Estadio", "Museo", "Invernadero", "Observatorio"],
        1,
        "Los museos conservan y muestran obras artísticas, científicas e históricas.",
    ),
    (
        "ART", 7, 99, 2,
        "¿A qué familia de instrumentos pertenecen la guitarra, el violín y el arpa?",
        ["Viento", "Cuerda", "Percusión", "Teclado electrónico"],
        1,
        "Producen sonido mediante la vibración de cuerdas tensadas.",
    ),
    (
        "ART", 7, 99, 2,
        "¿Qué arte escénica combina música, canto y actuación teatral en un escenario?",
        ["Escultura", "Ópera", "Cerámica", "Fotografía"],
        1,
        "La ópera integra música orquestal, canto lírico y representación dramática.",
    ),
    (
        "ART", 10, 99, 2,
        "¿De qué país es originario el baile tradicional conocido como flamenco?",
        ["México", "España", "Argentina", "Brasil"],
        1,
        "El flamenco nació en Andalucía, al sur de España, combinando cante, toque y baile.",
    ),
    (
        "ART", 10, 99, 3,
        "¿Qué escultor y pintor renacentista esculpió la famosa estatua de 'El David' en mármol?",
        ["Donatello", "Miguel Ángel", "Rafael Sanzio", "Sandro Botticelli"],
        1,
        "Miguel Ángel Buonarroti talló el David entre 1501 y 1504 en Florencia.",
    ),
    (
        "ART", 10, 99, 3,
        "¿Qué famoso museo de París alberga 'La Gioconda' y la 'Venus de Milo'?",
        ["Museo del Prado", "Museo del Louvre", "Museo Británico", "Galería Uffizi"],
        1,
        "El Museo del Louvre es uno de los museos de arte más visitados del mundo.",
    ),
    (
        "ART", 13, 99, 4,
        "¿Qué arquitecto español diseñó el Templo Expiatorio de la Sagrada Familia en Barcelona?",
        ["Santiago Calatrava", "Antoni Gaudí", "Rafael Moneo", "Ricardo Bofill"],
        1,
        "Antoni Gaudí fue el máximo exponente del modernismo catalán.",
    ),
    (
        "ART", 13, 99, 4,
        "¿Qué técnica pictórica consiste en pintar directamente sobre una pared con yeso húmedo?",
        ["Óleo sobre lienzo", "Pintura al fresco", "Grabado en madera", "Pastel seco"],
        1,
        "En la pintura al fresco los pigmentos se integran químicamente al secarse el revoque.",
    ),
    (
        "ART", 13, 99, 5,
        "¿Qué corriente artística del siglo XX representó el mundo de los sueños y el inconsciente, con figuras como Salvador Dalí?",
        ["Neoclasicismo", "Surrealismo", "Fauvismo", "Realismo"],
        1,
        "El surrealismo buscó liberar la imaginación y explorar el subconsciente en el arte.",
    ),
]


def seed_extra() -> None:
    """Inserta 60 preguntas nuevas verificando que no existan previamente en la base de datos."""
    settings = load_settings()
    engine = create_engine_from_settings(settings)
    session_factory = create_session_factory(engine)

    with session_factory() as session:
        source = session.execute(
            select(QuestionSource).where(QuestionSource.name == "SABERIA Base Inicial")
        ).scalar_one_or_none()
        if source is None:
            source = QuestionSource(
                name="SABERIA Base Inicial",
                license_code="CC-BY-4.0",
                attribution_text="Banco educativo inicial de SABERIA",
            )
            session.add(source)
            session.flush()

        pkg_uid = "11111111-1111-4111-8111-111111111111"
        package = session.execute(
            select(QuestionPackage).where(
                QuestionPackage.package_uid == pkg_uid,
                QuestionPackage.version == "1.1.0",
            )
        ).scalar_one_or_none()
        if package is None:
            package = QuestionPackage(
                package_uid=pkg_uid,
                name="Paquete Ampliado Familiar SABERIA",
                version="1.1.0",
                source_id=source.id,
                checksum_sha256=hashlib.sha256(b"saberia-seed-v1.1").hexdigest(),
            )
            session.add(package)
            session.flush()

        competency_by_cat: dict[str, Competency] = {}
        for cat_code, cat_name, sort_order, topic_code, topic_name, comp_code, comp_name in TAXONOMY:
            category = session.execute(
                select(Category).where(Category.code == cat_code)
            ).scalar_one_or_none()
            if category is None:
                category = Category(code=cat_code, name=cat_name, sort_order=sort_order)
                session.add(category)
                session.flush()

            topic = session.execute(
                select(Topic).where(
                    Topic.category_id == category.id,
                    Topic.code == topic_code,
                )
            ).scalar_one_or_none()
            if topic is None:
                topic = Topic(
                    category_id=category.id,
                    code=topic_code,
                    name=topic_name,
                    sort_order=1,
                )
                session.add(topic)
                session.flush()

            comp = session.execute(
                select(Competency).where(
                    Competency.topic_id == topic.id,
                    Competency.code == comp_code,
                )
            ).scalar_one_or_none()
            if comp is None:
                comp = Competency(
                    topic_id=topic.id,
                    code=comp_code,
                    name=comp_name,
                )
                session.add(comp)
                session.flush()

            competency_by_cat[cat_code] = comp

        inserted = 0
        now = datetime.now(timezone.utc)
        for idx, item in enumerate(EXTRA_QUESTIONS, start=1):
            cat_code, age_min, age_max, difficulty, prompt, options, correct_idx, explanation = item
            ext_id = f"SEED2-{cat_code}-{idx:03d}"

            content_hash = hashlib.sha256(
                f"{cat_code}|{prompt}|{'|'.join(options)}".encode("utf-8")
            ).hexdigest()

            exists = session.execute(
                select(Question.id).where(
                    (Question.external_id == ext_id) | (Question.content_hash == content_hash)
                )
            ).scalar_one_or_none()
            if exists is not None:
                continue

            question = Question(
                package_id=package.id,
                external_id=ext_id,
                language="es",
                competency_id=competency_by_cat[cat_code].id,
                qtype="single_choice",
                prompt=prompt,
                explanation=explanation,
                age_min=age_min,
                age_max=age_max,
                difficulty=difficulty,
                origin="own",
                status="published",
                validated_by="seed_questions_extra",
                validated_at=now,
                content_hash=content_hash,
            )
            session.add(question)
            session.flush()

            for pos, opt_text in enumerate(options, start=1):
                session.add(
                    QuestionOption(
                        question_id=question.id,
                        position=pos,
                        text=opt_text,
                        is_correct=(pos - 1 == correct_idx),
                    )
                )
            inserted += 1

        session.commit()
        print(f"Carga ampliada completada: {inserted} preguntas nuevas insertadas y publicadas.")


if __name__ == "__main__":
    seed_extra()