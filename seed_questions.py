"""Puebla la base de datos de SABERIA con un banco inicial de preguntas publicadas."""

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

# Cada tupla:
# (cat_code, age_min, age_max, difficulty, prompt, options, correct_idx, explanation)
QUESTIONS_DATA: list[tuple[str, int, int, int, str, list[str], int, str]] = [
    # ==================== MATEMÁTICAS (MAT) ====================
    (
        "MAT", 4, 9, 1,
        "Si tienes 3 manzanas rojas y te regalan 2 manzanas verdes, ¿cuántas tienes en total?",
        ["4 manzanas", "5 manzanas", "6 manzanas", "3 manzanas"],
        1,
        "Al sumar 3 + 2 obtenemos 5 manzanas en total.",
    ),
    (
        "MAT", 4, 12, 1,
        "¿Cuántos lados tiene un triángulo?",
        ["4 lados", "5 lados", "3 lados", "6 lados"],
        2,
        "Un triángulo es un polígono de exactamente 3 lados y 3 vértices.",
    ),
    (
        "MAT", 7, 99, 2,
        "¿Cuánto es 7 × 8?",
        ["54", "56", "64", "48"],
        1,
        "Siete multiplicado por ocho es igual a 56.",
    ),
    (
        "MAT", 7, 99, 2,
        "¿Cuántos minutos hay en dos horas y media?",
        ["120 minutos", "130 minutos", "150 minutos", "180 minutos"],
        2,
        "Cada hora tiene 60 minutos: 60 + 60 + 30 = 150 minutos.",
    ),
    (
        "MAT", 10, 99, 2,
        "Si un cuaderno cuesta 15 monedas y compras 4, ¿cuánto pagas en total?",
        ["45 monedas", "60 monedas", "50 monedas", "75 monedas"],
        1,
        "Multiplicar 15 × 4 da como resultado 60 monedas.",
    ),
    (
        "MAT", 10, 99, 3,
        "¿Cuál es el resultado de 3/4 + 1/2?",
        ["4/6", "5/4", "1", "3/2"],
        1,
        "Como 1/2 equivale a 2/4, al sumar 3/4 + 2/4 obtenemos 5/4.",
    ),
    (
        "MAT", 10, 99, 3,
        "¿Cuál es el área de un rectángulo de 9 cm de base y 4 cm de altura?",
        ["13 cm²", "26 cm²", "36 cm²", "18 cm²"],
        2,
        "El área de un rectángulo se calcula multiplicando base por altura: 9 × 4 = 36 cm².",
    ),
    (
        "MAT", 13, 99, 4,
        "Si 3x - 7 = 14, ¿cuál es el valor de x?",
        ["5", "7", "9", "21"],
        1,
        "Sumando 7 a ambos lados queda 3x = 21; al dividir entre 3 se obtiene x = 7.",
    ),
    (
        "MAT", 13, 99, 5,
        "¿Cuál es la derivada de f(x) = 3x² + 5x - 2?",
        ["6x + 5", "3x + 5", "6x² + 5", "6x - 2"],
        0,
        "Aplicando la regla de la potencia: d/dx(3x²) = 6x y d/dx(5x) = 5.",
    ),

    # ==================== CIENCIAS (SCI) ====================
    (
        "SCI", 4, 9, 1,
        "¿Qué necesitan las plantas para fabricar su propio alimento mediante la fotosíntesis?",
        ["Solo oscuridad", "Luz solar, agua y aire", "Únicamente hielo", "Aceite y sal"],
        1,
        "Las plantas usan luz solar, agua y dióxido de carbono para producir energía.",
    ),
    (
        "SCI", 4, 12, 1,
        "¿Cuál de estos animales es un mamífero marino?",
        ["Tiburón blanco", "Delfín", "Pulpo", "Salmón"],
        1,
        "El delfín respira aire con pulmones y alimenta a sus crías con leche.",
    ),
    (
        "SCI", 7, 99, 2,
        "¿Cuál es el planeta más grande del sistema solar?",
        ["Saturno", "Marte", "Júpiter", "Neptuno"],
        2,
        "Júpiter es un gigante gaseoso con más del doble de masa que los demás planetas juntos.",
    ),
    (
        "SCI", 7, 99, 2,
        "¿En qué estado se encuentra el agua cuando hierve a 100 °C al nivel del mar?",
        ["Sólido", "Gaseoso", "Plasmático", "Cristalino"],
        1,
        "A 100 °C el agua líquida pasa a vapor de agua (estado gaseoso).",
    ),
    (
        "SCI", 10, 99, 2,
        "¿Qué órgano del cuerpo humano bombea la sangre hacia todo el organismo?",
        ["Los pulmones", "El hígado", "El corazón", "El estómago"],
        2,
        "El corazón impulsa la sangre rica en oxígeno a través de las arterias.",
    ),
    (
        "SCI", 10, 99, 3,
        "¿Qué partícula subatómica tiene carga eléctrica negativa?",
        ["Protón", "Neutrón", "Electrón", "Positrón"],
        2,
        "Los electrones orbitan alrededor del núcleo atómico y poseen carga negativa.",
    ),
    (
        "SCI", 13, 99, 4,
        "¿Cuál es el símbolo químico del oro en la tabla periódica?",
        ["Ag", "Au", "Fe", "Go"],
        1,
        "El símbolo Au proviene del latín 'aurum', que significa oro.",
    ),
    (
        "SCI", 13, 99, 5,
        "¿Qué orgánulo celular es el principal responsable de producir ATP mediante respiración celular?",
        ["Ribosoma", "Mitocondria", "Aparato de Golgi", "Lisosoma"],
        1,
        "La mitocondria genera la mayor parte de la energía química (ATP) de la célula eucariota.",
    ),

    # ==================== HISTORIA (HIS) ====================
    (
        "HIS", 4, 12, 1,
        "¿Qué civilización antigua construyó las grandes pirámides de Guiza?",
        ["Los romanos", "Los egipcios", "Los vikingos", "Los griegos"],
        1,
        "Las pirámides de Guiza fueron edificadas en el Antiguo Egipto como tumbas reales.",
    ),
    (
        "HIS", 7, 99, 2,
        "¿En qué año llegó Cristóbal Colón por primera vez al continente americano?",
        ["1492", "1510", "1453", "1605"],
        0,
        "La expedición encabezada por Cristóbal Colón arribó a América el 12 de octubre de 1492.",
    ),
    (
        "HIS", 7, 99, 2,
        "¿Cómo se llamaba la ruta comercial que conectaba China con el Mediterráneo en la antigüedad?",
        ["Ruta del Oro", "Ruta de la Seda", "Camino Real", "Ruta del Ámbar"],
        1,
        "La Ruta de la Seda permitió el intercambio de mercancías, ideas y culturas entre Asia y Europa.",
    ),
    (
        "HIS", 10, 99, 2,
        "¿Qué invento de Johannes Gutenberg revolucionó la difusión de libros en el siglo XV?",
        ["El telégrafo", "La imprenta de tipos móviles", "La máquina de vapor", "El telescopio"],
        1,
        "La imprenta de tipos móviles facilitó la reproducción rápida y económica de textos.",
    ),
    (
        "HIS", 10, 99, 3,
        "¿Qué civilización prehispánica construyó la ciudadela de Machu Picchu en los Andes?",
        ["Maya", "Azteca", "Inca", "Olmeca"],
        2,
        "Machu Picchu fue construida por el Imperio inca en el siglo XV en los Andes peruanos.",
    ),
    (
        "HIS", 13, 99, 4,
        "¿En qué ciudad comenzó la Revolución Industrial a mediados del siglo XVIII?",
        ["París", "Gran Bretaña", "Berlín", "Roma"],
        1,
        "La Revolución Industrial se originó en Gran Bretaña impulsada por la máquina de vapor.",
    ),
    (
        "HIS", 13, 99, 5,
        "¿Qué tratado puso fin oficialmente a la Primera Guerra Mundial en 1919?",
        ["Tratado de Utrecht", "Tratado de Versalles", "Paz de Westfalia", "Tratado de Tordesillas"],
        1,
        "El Tratado de Versalles se firmó el 28 de junio de 1919 entre los Aliados y Alemania.",
    ),

    # ==================== GEOGRAFÍA (GEO) ====================
    (
        "GEO", 4, 12, 1,
        "¿Cuál es el océano más grande del planeta Tierra?",
        ["Océano Atlántico", "Océano Índico", "Océano Pacífico", "Océano Ártico"],
        2,
        "El océano Pacífico cubre aproximadamente un tercio de la superficie terrestre.",
    ),
    (
        "GEO", 7, 99, 2,
        "¿Cuál es la capital de Colombia?",
        ["Medellín", "Bogotá", "Cali", "Cartagena"],
        1,
        "Bogotá es la capital y ciudad más poblada de la República de Colombia.",
    ),
    (
        "GEO", 7, 99, 2,
        "¿En qué continente se encuentra el desierto del Sahara?",
        ["Asia", "África", "América", "Oceanía"],
        1,
        "El Sahara ocupa gran parte del norte de África y es el desierto cálido más extenso.",
    ),
    (
        "GEO", 10, 99, 2,
        "¿Cuál es el río más caudaloso del mundo?",
        ["Río Nilo", "Río Amazonas", "Río Danubio", "Río Misisipi"],
        1,
        "El río Amazonas descarga más agua al océano que los siete ríos siguientes juntos.",
    ),
    (
        "GEO", 10, 99, 3,
        "¿Qué cordillera recorre el borde occidental de América del Sur?",
        ["Los Alpes", "Los Andes", "El Himalaya", "Los Pirineos"],
        1,
        "La cordillera de los Andes es la cadena montañosa continental más larga del mundo.",
    ),
    (
        "GEO", 13, 99, 4,
        "¿Cuál es la capital de Japón?",
        ["Kioto", "Osaka", "Tokio", "Seúl"],
        2,
        "Tokio es la capital de Japón y una de las áreas metropolitanas más grandes del planeta.",
    ),
    (
        "GEO", 13, 99, 5,
        "¿Qué estrecho separa Europa de África entre España y Marruecos?",
        ["Estrecho de Bering", "Estrecho de Gibraltar", "Estrecho de Ormuz", "Canal de Suez"],
        1,
        "El estrecho de Gibraltar conecta el océano Atlántico con el mar Mediterráneo.",
    ),

    # ==================== LENGUAJE (LEN) ====================
    (
        "LEN", 4, 12, 1,
        "¿Cuál de las siguientes palabras es un sinónimo de 'alegre'?",
        ["Triste", "Contento", "Enojado", "Cansado"],
        1,
        "'Contento' comparte el mismo significado que 'alegre'.",
    ),
    (
        "LEN", 7, 99, 2,
        "¿Cómo se llaman las palabras que nombran personas, animales, cosas o lugares?",
        ["Verbos", "Sustantivos", "Adverbios", "Preposiciones"],
        1,
        "Los sustantivos designan seres, objetos, lugares o conceptos.",
    ),
    (
        "LEN", 7, 99, 2,
        "¿Cuál de estas palabras lleva tilde por ser esdrújula?",
        ["Camión", "Árbol", "Pájaro", "Reloj"],
        2,
        "'Pájaro' tiene la sílaba tónica en la antepenúltima sílaba, y todas las esdrújulas llevan tilde.",
    ),
    (
        "LEN", 10, 99, 2,
        "¿Quién escribió la novela 'Don Quijote de la Mancha'?",
        ["Gabriel García Márquez", "Miguel de Cervantes", "Federico García Lorca", "Lope de Vega"],
        1,
        "Miguel de Cervantes publicó la primera parte de El Quijote en 1605.",
    ),
    (
        "LEN", 10, 99, 3,
        "¿Qué figura literaria consiste en atribuir cualidades humanas a animales u objetos?",
        ["Hipérbole", "Personificación", "Aliteración", "Onomatopeya"],
        1,
        "La personificación o prosopopeya otorga rasgos humanos a seres inanimados o animales.",
    ),
    (
        "LEN", 13, 99, 4,
        "¿Quién escribió la novela 'Cien años de soledad'?",
        ["Mario Vargas Llosa", "Julio Cortázar", "Gabriel García Márquez", "Isabel Allende"],
        2,
        "Gabriel García Márquez publicó 'Cien años de soledad' en 1967, obra cumbre del realismo mágico.",
    ),
    (
        "LEN", 13, 99, 5,
        "¿Cómo se denomina el narrador que conoce todos los pensamientos y sentimientos de los personajes?",
        ["Narrador testigo", "Narrador omnisciente", "Narrador protagonista", "Narrador epistolar"],
        1,
        "El narrador omnisciente domina toda la historia y el mundo interior de cada personaje.",
    ),

    # ==================== ARTE Y CULTURA (ART) ====================
    (
        "ART", 4, 12, 1,
        "¿Qué color se obtiene al mezclar pintura azul y pintura amarilla?",
        ["Morado", "Verde", "Naranja", "Rojo"],
        1,
        "Azul y amarillo son colores primarios cuya mezcla produce el color secundario verde.",
    ),
    (
        "ART", 7, 99, 2,
        "¿Cuántas notas musicales básicas existen en la escala diatónica tradicional?",
        ["5 notas", "7 notas", "9 notas", "12 notas"],
        1,
        "Las siete notas musicales son Do, Re, Mi, Fa, Sol, La y Si.",
    ),
    (
        "ART", 7, 99, 2,
        "¿Quién pintó el famoso retrato conocido como 'La Mona Lisa' o 'La Gioconda'?",
        ["Pablo Picasso", "Leonardo da Vinci", "Vincent van Gogh", "Salvador Dalí"],
        1,
        "Leonardo da Vinci pintó La Gioconda durante el Renacimiento italiano.",
    ),
    (
        "ART", 10, 99, 2,
        "¿Qué instrumento musical tiene 88 teclas blancas y negras en su versión estándar?",
        ["Violín", "Piano", "Flauta traversa", "Trompeta"],
        1,
        "El piano moderno de concierto cuenta con 88 teclas (52 blancas y 36 negras).",
    ),
    (
        "ART", 10, 99, 3,
        "¿Qué artista neerlandés pintó 'La noche estrellada' en 1889?",
        ["Rembrandt", "Vincent van Gogh", "Johannes Vermeer", "Piet Mondrian"],
        1,
        "Vincent van Gogh creó 'La noche estrellada' durante su estancia en Saint-Rémy-de-Provence.",
    ),
    (
        "ART", 13, 99, 4,
        "¿Qué movimiento artístico liderado por Pablo Picasso y Georges Braque usa formas geométricas?",
        ["Impresionismo", "Cubismo", "Surrealismo", "Barroco"],
        1,
        "El cubismo descompone las figuras en planos y volúmenes geométricos simultáneos.",
    ),
    (
        "ART", 13, 99, 5,
        "¿Qué compositor alemán escribió la Novena Sinfonía estando prácticamente sordo?",
        ["Johann Sebastian Bach", "Wolfgang Amadeus Mozart", "Ludwig van Beethoven", "Franz Schubert"],
        2,
        "Ludwig van Beethoven estrenó su Novena Sinfonía en Viena en 1824.",
    ),
]


def seed() -> None:
    """Inserta categorías, temas, competencias y preguntas publicadas sin duplicar registros."""
    settings = load_settings()
    engine = create_engine_from_settings(settings)
    session_factory = create_session_factory(engine)

    with session_factory() as session:
        # 1. Fuente y paquete base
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
                QuestionPackage.version == "1.0.0",
            )
        ).scalar_one_or_none()
        if package is None:
            package = QuestionPackage(
                package_uid=pkg_uid,
                name="Paquete Inicial Familiar SABERIA",
                version="1.0.0",
                source_id=source.id,
                checksum_sha256=hashlib.sha256(b"saberia-seed-v1").hexdigest(),
            )
            session.add(package)
            session.flush()

        # 2. Taxonomía (Categoría -> Tema -> Competencia)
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

        # 3. Preguntas y opciones
        inserted = 0
        now = datetime.now(timezone.utc)
        for idx, item in enumerate(QUESTIONS_DATA, start=1):
            cat_code, age_min, age_max, difficulty, prompt, options, correct_idx, explanation = item
            ext_id = f"SEED-{cat_code}-{idx:03d}"

            exists = session.execute(
                select(Question.id).where(
                    Question.package_id == package.id,
                    Question.external_id == ext_id,
                )
            ).scalar_one_or_none()
            if exists is not None:
                continue

            content_hash = hashlib.sha256(
                f"{cat_code}|{prompt}|{'|'.join(options)}".encode("utf-8")
            ).hexdigest()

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
                validated_by="seed_questions",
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
        print(f"Carga completada: {inserted} preguntas nuevas insertadas y publicadas.")


if __name__ == "__main__":
    seed()