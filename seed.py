import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "quiz.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"

# Read the schema before opening SQLite so a missing file creates no database.
schema = SCHEMA_PATH.read_text(encoding="utf-8")
connection = sqlite3.connect(DB_PATH)
connection.execute("PRAGMA foreign_keys = ON;")

# Never replace existing quiz data when this setup script is run again.
existing_tables = connection.execute(
    "SELECT name FROM sqlite_master WHERE type = 'table' "
    "AND name NOT LIKE 'sqlite_%'"
).fetchall()
for (table_name,) in existing_tables:
    quoted_name = '"' + table_name.replace('"', '""') + '"'
    if connection.execute(f"SELECT 1 FROM {quoted_name} LIMIT 1").fetchone():
        connection.close()
        print(f"Database already contains data: {DB_PATH}")
        print("Setup skipped; existing data was preserved.")
        raise SystemExit(0)

connection.executescript(schema)
connection.execute("BEGIN") #Bundan sonra ekleyeceğimiz kullanıcıları, oturumları, soruları ve cevapları tek işlem grubu içinde hazırlıyoruz.
# executescript ile şema dosyasındaki tablo ve indeks komutlarını çalıştırıyorum. Ardından BEGIN ile örnek veri ekleme işlemlerini tek bir transaction içinde başlatıyorum.”

# ==================================================
# 50 USERS
# ==================================================

users = [
    ("20260001", "Berna Lale", "Yılmaz"),
    ("20260002", "Yağız Efe", "Koçer"),
    ("20260003", "Beril", "Anadut"),
    ("20260004", "Ceylin", "Başaran"),
    ("20260005", "Ali", "Yılmaz"),
    ("20260006", "Ayşe", "Kaya"),
    ("20260007", "Mehmet", "Demir"),
    ("20260008", "Zeynep", "Şahin"),
    ("20260009", "Elif", "Çelik"),
    ("20260010", "Can", "Aydın"),
    ("20260011", "Ece", "Arslan"),
    ("20260012", "Berk", "Koç"),
    ("20260013", "Selin", "Yıldız"),
    ("20260014", "Mert", "Öztürk"),
    ("20260015", "Deniz", "Aksoy"),
    ("20260016", "Ceren", "Kurt"),
    ("20260017", "Emre", "Polat"),
    ("20260018", "İrem", "Güneş"),
    ("20260019", "Kerem", "Taş"),
    ("20260020", "Derya", "Bulut"),
    ("20260021", "Onur", "Keskin"),
    ("20260022", "Naz", "Kılıç"),
    ("20260023", "Burak", "Aslan"),
    ("20260024", "Buse", "Erdoğan"),
    ("20260025", "Okan", "Karaca"),
    ("20260026", "Sude", "Kaplan"),
    ("20260027", "Tolga", "Eren"),
    ("20260028", "Melis", "Tunç"),
    ("20260029", "Barış", "Doğan"),
    ("20260030", "Gizem", "Çetin"),
    ("20260031", "Kaan", "Yalçın"),
    ("20260032", "İlayda", "Bozkurt"),
    ("20260033", "Arda", "Köse"),
    ("20260034", "Merve", "Tekin"),
    ("20260035", "Umut", "Sarı"),
    ("20260036", "Pelin", "Özdemir"),
    ("20260037", "Furkan", "Acar"),
    ("20260038", "Nisa", "Korkmaz"),
    ("20260039", "Serkan", "Avcı"),
    ("20260040", "Damla", "Işık"),
    ("20260041", "Hakan", "Uçar"),
    ("20260042", "Esra", "Sezer"),
    ("20260043", "Yusuf", "Durmaz"),
    ("20260044", "Beyza", "Toprak"),
    ("20260045", "Eren", "Özer"),
    ("20260046", "Aslı", "Kara"),
    ("20260047", "Batuhan", "Ateş"),
    ("20260048", "Cansu", "Önal"),
    ("20260049", "Murat", "Güler"),
    ("20260050", "Beste", "Şen")
]

for student_number, first_name, last_name in users:
    connection.execute(
        """
        INSERT INTO users (
            student_number,
            first_name,
            last_name
        )
        VALUES (?, ?, ?)

        ON CONFLICT(student_number) DO UPDATE SET
            first_name = excluded.first_name,
            last_name = excluded.last_name
        """,
        (
            student_number,
            first_name,
            last_name
        )
    )


# ==================================================
# 5 QUIZ SESSIONS
# ==================================================

sessions = [
    (
        1,
        "Databases & SQL",
        "finished",
        "2026-10-01 10:00:00",
        "2026-10-01 10:30:00"
    ),
    (
        2,
        "Python Programming",
        "finished",
        "2026-10-02 10:00:00",
        "2026-10-02 10:30:00"
    ),
    (
        3,
        "Java & Object-Oriented Programming",
        "ongoing",
        "2026-10-04 16:00:00",
        None
    ),
    (
        4,
        "Artificial Intelligence & Computer Science",
        "not_started",
        None,
        None
    ),
    (
        5,
        "DevOps & Software Engineering",
        "not_started",
        None,
        None
    )
]

for session_id, title, status, start_time, end_time in sessions:
    connection.execute(
        """
        INSERT INTO sessions (
            session_id,
            title,
            status,
            start_time,
            end_time
        )
        VALUES (?, ?, ?, ?, ?)

        ON CONFLICT(session_id) DO UPDATE SET
            title = excluded.title,
            status = excluded.status,
            start_time = excluded.start_time,
            end_time = excluded.end_time
        """,
        (
            session_id,
            title,
            status,
            start_time,
            end_time
        )
    )


# ==================================================
# 100 QUESTIONS
# ==================================================

question_banks = {

    # --------------------------------------------------
    # SESSION 1 - DATABASES & SQL
    # --------------------------------------------------

    1: [
        (
            "Why is a relational DBMS generally more suitable than plain CSV files for transactional business data?",
            "It can enforce constraints, transactions, concurrency control and recovery",
            [
                "CSV automatically creates foreign keys",
                "CSV provides the same transaction isolation as a DBMS",
                "CSV automatically recovers every failed transaction"
            ]
        ),
        (
            "Which workload type is most suitable for processing many short customer orders and inventory updates?",
            "OLTP",
            [
                "OLAP",
                "Static file serving",
                "Batch-only analytics"
            ]
        ),
        (
            "What is the main responsibility of a database buffer pool manager?",
            "Caching database pages and coordinating transfers between memory and storage",
            [
                "Choosing database user passwords",
                "Writing SQL queries for developers",
                "Creating foreign keys automatically"
            ]
        ),
        (
            "Why is connection pooling useful for a database-backed web application?",
            "It reuses a limited number of database connections across requests",
            [
                "It removes all database connection limits",
                "It replaces database transactions",
                "It creates a permanent database connection for every user"
            ]
        ),
        (
            "Why is a many-to-many relationship usually represented with a separate relation?",
            "The relationship can be stored as rows with its own attributes and constraints",
            [
                "It eliminates the need for primary keys",
                "It prevents every possible database anomaly",
                "It avoids all JOIN operations"
            ]
        ),
        (
            "What does ON DELETE RESTRICT do when a parent row is referenced by another table?",
            "It prevents deletion while dependent rows still reference it",
            [
                "It automatically deletes every child row",
                "It changes every foreign key to NULL",
                "It leaves invalid foreign key references"
            ]
        ),
        (
            "Why should an important business rule also be enforced with a CHECK constraint?",
            "It protects the rule regardless of which application writes the data",
            [
                "CHECK works only for frontend applications",
                "CHECK is used only while reading data",
                "CHECK automatically creates an index"
            ]
        ),
        (
            "Why might a database use a surrogate key instead of a customer email as the main identifier?",
            "It separates row identity from business values that may change",
            [
                "Natural keys can never be unique",
                "Surrogate keys remove the need for foreign keys",
                "SQL requires every table to use a surrogate key"
            ]
        ),
        (
            "In relational algebra, which operation conceptually corresponds to filtering rows with SQL WHERE?",
            "Selection",
            [
                "Projection",
                "Cartesian product",
                "Union"
            ]
        ),
        (
            "Which SQL operation combines related rows from different tables?",
            "JOIN",
            [
                "ORDER BY",
                "DISTINCT",
                "LIMIT"
            ]
        ),
        (
            "In the conventional logical processing of a SELECT query, which clause is processed before WHERE?",
            "FROM",
            [
                "ORDER BY",
                "SELECT",
                "LIMIT"
            ]
        ),
        (
            "What is the result of NULL = NULL in SQL three-valued logic?",
            "UNKNOWN",
            [
                "TRUE",
                "FALSE",
                "ZERO"
            ]
        ),
        (
            "What anomaly can occur when deleting the final row containing information about another entity also removes that entity's information?",
            "Deletion anomaly",
            [
                "Sorting anomaly",
                "Index anomaly",
                "Join anomaly"
            ]
        ),
        (
            "What does the functional dependency X -> Y mean?",
            "Rows with the same X value must also have the same Y value",
            [
                "X and Y must contain the same number of columns",
                "Y must always be a foreign key",
                "Every X value must be unique"
            ]
        ),
        (
            "A non-key attribute depends on only part of a composite candidate key. Which normal form is violated?",
            "Second Normal Form (2NF)",
            [
                "First Normal Form (1NF)",
                "Fourth Normal Form (4NF)",
                "No normal form is violated"
            ]
        ),
        (
            "What is a possible trade-off of database normalization?",
            "Reduced redundancy may require additional JOINs for combined reads",
            [
                "Normalization removes the need for constraints",
                "Normalization prevents every possible anomaly",
                "Normalized databases cannot use indexes"
            ]
        ),
        (
            "Which ACID property means that a transaction completes entirely or not at all?",
            "Atomicity",
            [
                "Isolation",
                "Durability",
                "Consistency"
            ]
        ),
        (
            "What problem can occur when two transactions update stock using the same stale value?",
            "A race condition can produce an incorrect final state",
            [
                "The database automatically deletes the table",
                "Both transactions must always fail",
                "The foreign key automatically changes"
            ]
        ),
        (
            "Which anomaly occurs when one transaction reads the same row twice and receives different committed values?",
            "Non-repeatable read",
            [
                "Dirty write",
                "Dead column",
                "Duplicate key"
            ]
        ),
        (
            "What is SELECT ... FOR UPDATE commonly used for?",
            "Locking selected rows so competing updates can be coordinated",
            [
                "Deleting selected rows immediately",
                "Creating an index",
                "Disabling transaction isolation"
            ]
        )
    ],


    # --------------------------------------------------
    # SESSION 2 - PYTHON PROGRAMMING
    # --------------------------------------------------

    2: [
        (
            "Which keyword is used to define a function in Python?",
            "def",
            ["func", "function", "method"]
        ),
        (
            "Which Python data type stores True or False values?",
            "bool",
            ["str", "float", "list"]
        ),
        (
            "What is the purpose of a Python dictionary?",
            "To store key-value pairs",
            [
                "To store only integer values",
                "To compile Python code",
                "To create database indexes"
            ]
        ),
        (
            "What is the main difference between a list and a tuple in Python?",
            "Lists are mutable while tuples are immutable",
            [
                "Tuples can only store numbers",
                "Lists cannot contain strings",
                "Tuples cannot contain multiple values"
            ]
        ),
        (
            "Which function is commonly used to display output in Python?",
            "print()",
            ["show()", "echo()", "display_text()"]
        ),
        (
            "Which keyword starts a conditional statement in Python?",
            "if",
            ["when", "case", "condition"]
        ),
        (
            "Which loop is commonly used to iterate over a sequence?",
            "for",
            ["switch", "case", "select"]
        ),
        (
            "Which keyword immediately exits a loop?",
            "break",
            ["skip", "continue", "pass"]
        ),
        (
            "Which keyword skips the remainder of the current loop iteration?",
            "continue",
            ["break", "return", "stop"]
        ),
        (
            "What does len() return in Python?",
            "The number of items in an object",
            [
                "The memory address of an object",
                "The data type of an object",
                "The final item in an object"
            ]
        ),
        (
            "Which operator is used for exponentiation in Python?",
            "**",
            ["^", "//", "%%"]
        ),
        (
            "Which operator checks whether two values are equal?",
            "==",
            ["=", ":=", "=>"]
        ),
        (
            "Which keyword is used to load a Python module?",
            "import",
            ["include", "using", "module"]
        ),
        (
            "Which structure is commonly used for exception handling in Python?",
            "try-except",
            ["if-switch", "catch-only", "for-exception"]
        ),
        (
            "Which list method adds an item to the end of a list?",
            "append()",
            ["push()", "add()", "insertEnd()"]
        ),
        (
            "What does a Python class represent?",
            "A blueprint for creating objects",
            [
                "A database table only",
                "A loop structure",
                "A text file"
            ]
        ),
        (
            "Which special method is commonly used to initialize a Python object?",
            "__init__",
            ["__start__", "__main__", "__object__"]
        ),
        (
            "What does the open() function allow a Python program to do?",
            "Open a file for reading or writing",
            [
                "Start a web server automatically",
                "Create a Java object",
                "Install a Python package"
            ]
        ),
        (
            "What is a Python module?",
            "A file containing reusable Python code",
            [
                "Only a database connection",
                "A CPU process",
                "A type of SQL constraint"
            ]
        ),
        (
            "What does pip commonly do in Python development?",
            "Installs and manages Python packages",
            [
                "Compiles Java programs",
                "Creates SQL foreign keys",
                "Manages Git branches"
            ]
        )
    ],


    # --------------------------------------------------
    # SESSION 3 - JAVA & OOP
    # --------------------------------------------------

    3: [
        (
            "Which keyword is used to define a class in Java?",
            "class",
            ["object", "struct", "define"]
        ),
        (
            "Which method is the standard entry point of a Java application?",
            "main()",
            ["run()", "start()", "init()"]
        ),
        (
            "Which keyword creates a new Java object?",
            "new",
            ["make", "create", "object"]
        ),
        (
            "Which OOP principle hides internal implementation details?",
            "Encapsulation",
            ["Compilation", "Iteration", "Linking"]
        ),
        (
            "Which OOP principle allows one class to derive properties and behavior from another?",
            "Inheritance",
            ["Compilation", "Iteration", "Indexing"]
        ),
        (
            "Which keyword is used for class inheritance in Java?",
            "extends",
            ["inherits", "derives", "superclass"]
        ),
        (
            "Which keyword refers to the current Java object?",
            "this",
            ["self", "current", "object"]
        ),
        (
            "Which keyword can access a parent class constructor or member?",
            "super",
            ["parent", "base", "upper"]
        ),
        (
            "Which access modifier limits access to the same class?",
            "private",
            ["public", "protected", "static"]
        ),
        (
            "Which Java primitive type commonly stores whole numbers?",
            "int",
            ["String", "boolean", "ArrayList"]
        ),
        (
            "Which Java primitive type stores true or false?",
            "boolean",
            ["bool", "bit", "logical"]
        ),
        (
            "Which character terminates most Java statements?",
            ";",
            [":", ",", "."]
        ),
        (
            "Which keyword can prevent a Java variable from being reassigned?",
            "final",
            ["constant", "fixed", "locked"]
        ),
        (
            "Which structure is commonly used for Java exception handling?",
            "try-catch",
            ["if-case", "loop-catch", "error-switch"]
        ),
        (
            "Which keyword declares an interface in Java?",
            "interface",
            ["protocol", "contract", "abstractclass"]
        ),
        (
            "Which keyword allows a Java class to use an interface?",
            "implements",
            ["extends", "inherits", "includes"]
        ),
        (
            "What is method overloading?",
            "Using the same method name with different parameter lists",
            [
                "Deleting an inherited method",
                "Changing the class name",
                "Making every method private"
            ]
        ),
        (
            "What is method overriding?",
            "Redefining an inherited method in a subclass",
            [
                "Creating two unrelated classes",
                "Deleting a constructor",
                "Changing a variable name"
            ]
        ),
        (
            "Which Java collection provides a dynamically sized ordered list?",
            "ArrayList",
            ["Thread", "Integer", "Boolean"]
        ),
        (
            "What is polymorphism in object-oriented programming?",
            "The ability to use a common interface with different object behaviors",
            [
                "Storing all variables globally",
                "Preventing inheritance",
                "Creating only one object from a class"
            ]
        )
    ],


    # --------------------------------------------------
    # SESSION 4 - AI & COMPUTER SCIENCE
    # --------------------------------------------------

    4: [
        (
            "What does AI stand for?",
            "Artificial Intelligence",
            ["Automated Internet", "Advanced Interface", "Algorithmic Integration"]
        ),
        (
            "Which type of machine learning uses labeled training data?",
            "Supervised learning",
            ["Unsupervised learning", "Random learning", "Static learning"]
        ),
        (
            "Which type of machine learning typically works with unlabeled data?",
            "Unsupervised learning",
            ["Supervised learning", "Compiled learning", "Manual learning"]
        ),
        (
            "Which machine learning task predicts a category or class label?",
            "Classification",
            ["Regression", "Sorting", "Indexing"]
        ),
        (
            "Which machine learning task predicts a continuous numerical value?",
            "Regression",
            ["Classification", "Hashing", "Sorting"]
        ),
        (
            "Which algorithm is commonly used for clustering?",
            "K-Means",
            ["Bubble Sort", "Binary Search", "Linear Search"]
        ),
        (
            "What is training data used for?",
            "Teaching a machine learning model patterns from examples",
            [
                "Deleting a database",
                "Compiling Java source code",
                "Creating network cables"
            ]
        ),
        (
            "What is a feature in machine learning?",
            "An input variable used by a model",
            [
                "Only the final prediction",
                "A compiler error",
                "A database password"
            ]
        ),
        (
            "What is a label in supervised learning?",
            "The target output",
            [
                "A database table name",
                "A random password",
                "A server address"
            ]
        ),
        (
            "What is overfitting?",
            "When a model fits training data too closely and performs poorly on new data",
            [
                "When a model has no input data",
                "When a database has many tables",
                "When source code cannot compile"
            ]
        ),
        (
            "Which data structure follows Last In, First Out?",
            "Stack",
            ["Queue", "Graph", "Tree"]
        ),
        (
            "Which data structure follows First In, First Out?",
            "Queue",
            ["Stack", "Tree", "Set"]
        ),
        (
            "What does CPU stand for?",
            "Central Processing Unit",
            [
                "Computer Personal Utility",
                "Central Program User",
                "Core Processing Upload"
            ]
        ),
        (
            "Which number system uses only 0 and 1?",
            "Binary",
            ["Decimal", "Octal", "Hexadecimal"]
        ),
        (
            "What is an algorithm?",
            "A step-by-step procedure for solving a problem",
            [
                "A physical computer component",
                "A database account",
                "A programming language"
            ]
        ),
        (
            "Which data structure contains nodes connected by edges?",
            "Graph",
            ["Integer", "String", "Boolean"]
        ),
        (
            "Which search algorithm normally requires sorted input?",
            "Binary Search",
            ["Linear Search", "Random Search", "Depth First Search"]
        ),
        (
            "What is RAM mainly used for?",
            "Temporary working memory",
            [
                "Permanent archival storage",
                "Internet connectivity",
                "Source code printing"
            ]
        ),
        (
            "Artificial neural networks are loosely inspired by what?",
            "Biological neural systems",
            ["SQL tables", "File directories", "Network cables"]
        ),
        (
            "What does NLP stand for in artificial intelligence?",
            "Natural Language Processing",
            [
                "Network Logic Protocol",
                "Numeric Learning Process",
                "New Language Program"
            ]
        )
    ],


    # --------------------------------------------------
    # SESSION 5 - DEVOPS & SOFTWARE ENGINEERING
    # --------------------------------------------------

    5: [
        (
            "What is Git primarily used for?",
            "Version control",
            ["Database hosting", "Image editing", "Machine learning"]
        ),
        (
            "Which Git command creates a local copy of a remote repository?",
            "git clone",
            ["git push", "git merge", "git delete"]
        ),
        (
            "Which Git command sends local commits to a remote repository?",
            "git push",
            ["git pull", "git clone", "git status"]
        ),
        (
            "Which Git command downloads and integrates remote changes?",
            "git pull",
            ["git commit", "git init", "git log"]
        ),
        (
            "What is a Git branch?",
            "An independent line of development",
            ["A database table", "A Java class", "A server password"]
        ),
        (
            "What is a pull request mainly used for?",
            "Proposing and reviewing code changes",
            [
                "Deleting a repository",
                "Installing Python",
                "Creating a SQL table"
            ]
        ),
        (
            "What does CI commonly stand for?",
            "Continuous Integration",
            ["Computer Interface", "Code Internet", "Central Installation"]
        ),
        (
            "What does CD commonly refer to in DevOps?",
            "Continuous Delivery or Continuous Deployment",
            ["Code Deletion", "Computer Design", "Central Database"]
        ),
        (
            "What is Docker mainly used for?",
            "Containerization",
            ["Spreadsheet editing", "Image drawing", "SQL aggregation"]
        ),
        (
            "What is a Docker container?",
            "An isolated environment for running an application",
            [
                "A physical database server",
                "A Git branch",
                "A Java variable"
            ]
        ),
        (
            "What is an API used for?",
            "Allowing software systems to communicate",
            [
                "Increasing CPU clock speed",
                "Replacing all databases",
                "Formatting hard drives"
            ]
        ),
        (
            "Which protocol is commonly used by REST APIs?",
            "HTTP",
            ["HDMI", "USB", "SATA"]
        ),
        (
            "Which HTTP method is commonly used to retrieve data?",
            "GET",
            ["POST", "DELETE", "PATCH"]
        ),
        (
            "Which HTTP method is commonly used to create a resource?",
            "POST",
            ["GET", "HEAD", "TRACE"]
        ),
        (
            "What is unit testing?",
            "Testing small individual parts of software",
            [
                "Testing only internet speed",
                "Testing hardware cables",
                "Testing only database passwords"
            ]
        ),
        (
            "What is a software bug?",
            "An error or defect in software",
            [
                "A Git repository",
                "A successful deployment",
                "A database index"
            ]
        ),
        (
            "What is software deployment?",
            "Making software available in a target environment",
            [
                "Deleting source code",
                "Creating a variable",
                "Sorting an array"
            ]
        ),
        (
            "What does IDE stand for?",
            "Integrated Development Environment",
            [
                "Internet Data Engine",
                "Internal Deployment Event",
                "Integrated Database Entry"
            ]
        ),
        (
            "What is code review?",
            "Examining code changes for quality and correctness",
            [
                "Deleting all project files",
                "Installing an operating system",
                "Creating random passwords"
            ]
        ),
        (
            "What is a README file commonly used for?",
            "Explaining a project and how to use it",
            [
                "Storing user passwords",
                "Compiling Java automatically",
                "Replacing a database"
            ]
        )
    ]
}


# ==================================================
# MIXED CORRECT ANSWER POSITIONS
# ==================================================

correct_answer_patterns = {

    1: [
        "A", "B", "C", "A", "D",
        "C", "B", "A", "D", "B",
        "C", "D", "A", "B", "C",
        "D", "B", "A", "C", "D"
    ],

    2: [
        "C", "A", "D", "B", "A",
        "C", "B", "D", "A", "C",
        "D", "B", "C", "A", "B",
        "D", "C", "B", "A", "D"
    ],

    3: [
        "B", "D", "A", "C", "B",
        "A", "D", "C", "A", "B",
        "D", "C", "B", "A", "C",
        "D", "A", "B", "D", "C"
    ],

    4: [
        "D", "C", "B", "A", "C",
        "D", "A", "B", "D", "A",
        "C", "B", "A", "D", "B",
        "C", "A", "C", "D", "B"
    ],

    5: [
        "A", "C", "B", "D", "B",
        "A", "C", "D", "C", "B",
        "A", "D", "B", "C", "D",
        "A", "D", "B", "C", "A"
    ]
}


# ==================================================
# INSERT QUESTIONS, OPTIONS AND SESSION RELATIONS
# ==================================================

option_labels = ["A", "B", "C", "D"]

for session_id, questions in question_banks.items():

    for question_order, question_data in enumerate(
        questions,
        start=1
    ):
        #Daha önce sorduğun “sıraların 1, 2, 3 diye ardışık olmasını sağlayan kod” tam olarak bu enumerate(..., start=1) bölümüdür.

        question_text, correct_answer, wrong_answers = question_data

        correct_label = correct_answer_patterns[
            session_id
        ][
            question_order - 1
        ]


        # ----------------------------------------------
        # CREATE QUESTION
        # ----------------------------------------------

        cursor = connection.execute(
            """
            INSERT INTO questions (
                question_text
            )
            VALUES (?)
            """,
            (question_text,)
        )

        question_id = cursor.lastrowid


        # ----------------------------------------------
        # CONNECT QUESTION TO SESSION
        # ----------------------------------------------

        connection.execute(
            """
            INSERT INTO session_questions (
                session_id,
                question_id,
                question_order
            )
            VALUES (?, ?, ?)
            """,
            (
                session_id,
                question_id,
                question_order
            )
        )


        # ----------------------------------------------
        # CREATE A / B / C / D OPTION ORDER
        # ----------------------------------------------

        correct_index = option_labels.index(
            correct_label
        )

        ordered_options = []
        wrong_answer_index = 0

        for index in range(4):

            if index == correct_index:

                ordered_options.append(
                    correct_answer
                )

            else:

                ordered_options.append(
                    wrong_answers[
                        wrong_answer_index
                    ]
                )

                wrong_answer_index += 1


        # ----------------------------------------------
        # INSERT OPTIONS
        # ----------------------------------------------

        for option_label, option_text in zip(
            option_labels,
            ordered_options
        ):

            is_correct = (
                1
                if option_label == correct_label
                else 0
            )

            connection.execute(
                """
                INSERT INTO question_options (
                    question_id,
                    option_label,
                    option_text,
                    is_correct
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    question_id,
                    option_label,
                    option_text,
                    is_correct
                )
            )


# ==================================================
# SAMPLE ANSWERS
# ==================================================

# Sabit tohum: her çalıştırmada aynı cevaplar üretilir.
random.seed(42)

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
BLANK_PROBABILITY = 0.05

# oturum_id: cevap veren kullanıcı sayısı
participants_per_session = {
    1: 40,
    2: 35,
    3: 25
}

all_user_ids = [
    row[0]
    for row in connection.execute(
        "SELECT user_id FROM users ORDER BY user_id"
    )
]

for session_id, participant_count in participants_per_session.items():

    status, start_text = connection.execute(
        "SELECT status, start_time FROM sessions WHERE session_id = ?",
        (session_id,)
    ).fetchone()

    start_time = datetime.strptime(start_text, TIME_FORMAT)


    # ----------------------------------------------
    # Oturumdaki soruları ve şıkları oku
    # {sıra: [soru_id, doğru_şık_id, [yanlış_şık_idleri]]}
    # ----------------------------------------------

    session_data = {}

    rows = connection.execute(
        """
        SELECT
            sq.question_order,
            sq.question_id,
            o.option_id,
            o.is_correct
        FROM session_questions sq
        JOIN question_options o
            ON o.question_id = sq.question_id
        WHERE sq.session_id = ?
        ORDER BY sq.question_order, o.option_label
        """,
        (session_id,)
    ).fetchall()

    for order, question_id, option_id, is_correct in rows:

        entry = session_data.setdefault(
            order,
            [question_id, None, []]
        )

        if is_correct:
            entry[1] = option_id
        else:
            entry[2].append(option_id)

    total_questions = len(session_data)


    # ----------------------------------------------
    # Her katılımcı için cevap üret
    # ----------------------------------------------

    for user_id in random.sample(all_user_ids, participant_count):

        # Kullanıcının doğru cevaplama olasılığı
        skill = random.uniform(0.45, 0.95)

        if status == "finished":
            # Bitmiş oturum: tüm sorular cevaplanmış
            questions_to_answer = total_questions
        else:
            # Sürmekte olan oturum: kullanıcılar farklı noktalarda
            questions_to_answer = random.randint(
                3,
                total_questions - 5
            )

        for order in range(1, questions_to_answer + 1):

            question_id, correct_id, wrong_ids = session_data[order]

            if random.random() < BLANK_PROBABILITY:
                selected_option_id = None          # boş cevap
            elif random.random() < skill:
                selected_option_id = correct_id    # doğru cevap
            else:
                selected_option_id = random.choice(wrong_ids)  # yanlış

            # Cevap zamanı oturumun zaman aralığı içinde kalır
            answered_at = start_time + timedelta(
                seconds=(order - 1) * 60 + random.randint(0, 50)
            )

            connection.execute(
                """
                INSERT INTO answers (
                    user_id,
                    session_id,
                    question_id,
                    selected_option_id,
                    answered_at
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    session_id,
                    question_id,
                    selected_option_id,
                    answered_at.strftime(TIME_FORMAT)
                )
            )


# ==================================================
# SAVE CHANGES
# ==================================================

connection.commit()


# ==================================================
# VERIFY COUNTS
# ==================================================

user_count = connection.execute(
    "SELECT COUNT(*) FROM users"
).fetchone()[0]

session_count = connection.execute(
    "SELECT COUNT(*) FROM sessions"
).fetchone()[0]

question_count = connection.execute(
    "SELECT COUNT(*) FROM questions"
).fetchone()[0]

option_count = connection.execute(
    "SELECT COUNT(*) FROM question_options"
).fetchone()[0]

session_question_count = connection.execute(
    "SELECT COUNT(*) FROM session_questions"
).fetchone()[0]

answer_count = connection.execute(
    "SELECT COUNT(*) FROM answers"
).fetchone()[0]


connection.close()


print("Database and tables are ready.")
print(f"Users: {user_count}")
print(f"Sessions: {session_count}")
print(f"Questions: {question_count}")
print(f"Question options: {option_count}")
print(f"Session-question relations: {session_question_count}")
print(f"Answers: {answer_count}")