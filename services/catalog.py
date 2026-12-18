"""
Subject library: common subjects of Indian undergraduate and postgraduate courses with their main
chapters/units, estimated study hours and a difficulty rating (1-5).

These are typical syllabus units to start from. Universities differ, so the student can rename,
add or remove chapters and change the hours before saving.

Chapter names for Financial Management, Business Law and Cost Accounting match the sample question
bank, so mock tests on those chapters feed straight into the adaptive planner.
"""

# subject name -> list of (chapter, estimated hours, difficulty 1-5)
SUBJECT_LIBRARY = {
    # ------------------------------------------------------------------ Commerce & management
    "Financial Management": [
        ("Introduction to Financial Management", 3, 2), ("Time Value of Money", 6, 3), ("Capital Budgeting", 8, 4),
        ("Cost of Capital", 6, 4), ("Capital Structure and Leverage", 6, 4), ("Dividend Decisions", 4, 3),
        ("Working Capital Management", 7, 3)],
    "Business Law": [
        ("Indian Contract Act, 1872", 8, 3), ("Sale of Goods Act, 1930", 5, 2),
        ("Negotiable Instruments Act, 1881", 5, 3), ("Indian Partnership Act, 1932", 4, 2),
        ("Limited Liability Partnership Act, 2008", 3, 2), ("Consumer Protection Act, 2019", 3, 2)],
    "Cost Accounting": [
        ("Cost Concepts and Cost Sheet", 4, 2), ("Material Cost Control", 6, 3), ("Labour Cost", 5, 3),
        ("Overheads", 6, 4), ("Marginal Costing and CVP Analysis", 7, 4),
        ("Standard Costing and Variance Analysis", 7, 5), ("Budgetary Control", 5, 3)],
    "Financial Accounting": [
        ("Accounting Concepts and Principles", 3, 2), ("Journal, Ledger and Trial Balance", 5, 2),
        ("Bank Reconciliation Statement", 3, 2), ("Depreciation", 4, 3), ("Final Accounts", 7, 3),
        ("Rectification of Errors", 4, 3), ("Accounts of Non-Profit Organisations", 4, 3)],
    "Corporate Accounting": [
        ("Issue and Forfeiture of Shares", 5, 3), ("Redemption of Preference Shares and Debentures", 5, 3),
        ("Company Final Accounts", 7, 4), ("Amalgamation and Absorption", 7, 5),
        ("Internal Reconstruction", 5, 4), ("Consolidated Financial Statements", 6, 5)],
    "Management Accounting": [
        ("Nature of Management Accounting", 2, 2), ("Ratio Analysis", 6, 3), ("Cash Flow Statement", 6, 4),
        ("Fund Flow Analysis", 4, 3), ("Budgeting", 5, 3), ("Decision Making with Marginal Costing", 5, 4)],
    "Income Tax": [
        ("Basic Concepts and Residential Status", 5, 3), ("Income from Salaries", 6, 4),
        ("Income from House Property", 4, 3), ("Profits and Gains of Business or Profession", 7, 4),
        ("Capital Gains", 6, 4), ("Income from Other Sources", 3, 2), ("Deductions and Computation of Tax", 5, 4)],
    "Goods and Services Tax (GST)": [
        ("Introduction to GST and Constitutional Framework", 3, 2), ("Supply, Levy and Collection", 5, 3),
        ("Place and Time of Supply", 4, 4), ("Input Tax Credit", 5, 4), ("Registration, Returns and Payment", 4, 3)],
    "Auditing": [
        ("Nature and Objectives of Audit", 3, 2), ("Audit Planning and Programme", 4, 3),
        ("Internal Control and Internal Check", 4, 3), ("Vouching and Verification", 5, 3),
        ("Company Auditor and Audit Report", 4, 3)],
    "Company Law": [
        ("Nature and Types of Companies", 4, 2), ("Incorporation, MoA and AoA", 5, 3), ("Prospectus and Shares", 5, 3),
        ("Directors and Key Managerial Personnel", 5, 3), ("Meetings and Resolutions", 4, 3),
        ("Winding Up", 4, 3)],
    "Business Economics": [
        ("Demand and Elasticity", 5, 3), ("Theory of Production", 4, 3), ("Cost and Revenue Analysis", 5, 3),
        ("Market Structures", 6, 4), ("National Income", 4, 3), ("Inflation and Money", 4, 3)],
    "Managerial Economics": [
        ("Nature and Scope of Managerial Economics", 2, 2), ("Demand Analysis and Forecasting", 5, 3),
        ("Production and Cost Analysis", 5, 3), ("Pricing under Market Structures", 6, 4),
        ("Macroeconomic Environment", 4, 3)],
    "Business Statistics": [
        ("Collection and Presentation of Data", 3, 2), ("Measures of Central Tendency", 4, 2),
        ("Measures of Dispersion", 4, 3), ("Correlation and Regression", 6, 4), ("Index Numbers", 4, 3),
        ("Time Series Analysis", 5, 3), ("Probability and Distributions", 6, 4)],
    "Principles of Management": [
        ("Evolution of Management Thought", 4, 2), ("Planning and Decision Making", 4, 2), ("Organising", 4, 2),
        ("Staffing", 3, 2), ("Directing and Leadership", 4, 2), ("Controlling", 3, 2)],
    "Organisational Behaviour": [
        ("Foundations of Organisational Behaviour", 3, 2), ("Personality and Perception", 4, 3),
        ("Motivation Theories", 5, 3), ("Group Dynamics and Teams", 4, 2), ("Leadership", 4, 3),
        ("Organisational Change and Culture", 4, 3)],
    "Marketing Management": [
        ("Marketing Concepts and Environment", 4, 2), ("Consumer Behaviour", 5, 3),
        ("Segmentation, Targeting and Positioning", 5, 3), ("Product and Branding", 5, 3), ("Pricing", 4, 3),
        ("Distribution Channels", 4, 2), ("Integrated Marketing Communication", 5, 3), ("Digital Marketing", 4, 3)],
    "Human Resource Management": [
        ("Introduction to HRM", 3, 2), ("Human Resource Planning", 4, 2), ("Recruitment and Selection", 4, 2),
        ("Training and Development", 4, 2), ("Performance Appraisal", 4, 3), ("Compensation Management", 4, 3),
        ("Industrial Relations", 4, 3)],
    "Operations Management": [
        ("Introduction to Operations", 3, 2), ("Forecasting", 5, 3), ("Facility Location and Layout", 4, 3),
        ("Production Planning and Scheduling", 5, 4), ("Inventory Management", 5, 4),
        ("Quality Management and Six Sigma", 5, 3), ("Supply Chain Management", 4, 3)],
    "Quantitative Techniques": [
        ("Linear Programming", 7, 4), ("Transportation and Assignment Problems", 6, 4), ("Decision Theory", 4, 3),
        ("Queuing Theory", 5, 4), ("PERT and CPM", 5, 3)],
    "Business Research Methods": [
        ("Research Process and Design", 4, 2), ("Data Collection Methods", 4, 2), ("Sampling", 4, 3),
        ("Measurement and Scaling", 4, 3), ("Hypothesis Testing", 6, 4), ("Report Writing", 3, 2)],
    "Strategic Management": [
        ("Vision, Mission and Objectives", 3, 2), ("Environmental Analysis", 4, 3),
        ("Internal Analysis and Competitive Advantage", 4, 3), ("Corporate and Business Strategies", 5, 3),
        ("Strategy Implementation", 4, 3), ("Strategic Evaluation and Control", 3, 3)],
    "Business Communication": [
        ("Communication Process and Barriers", 3, 1), ("Business Letters and Emails", 4, 2),
        ("Report Writing", 4, 2), ("Presentation Skills", 3, 2), ("Interviews and Group Discussions", 3, 2)],
    "Business Environment": [
        ("Economic Environment", 4, 2), ("Political and Legal Environment", 3, 2), ("Social and Cultural Environment", 3, 2),
        ("Economic Policies and Reforms", 4, 3), ("Global Environment and WTO", 4, 3)],
    "Entrepreneurship Development": [
        ("Entrepreneurship Concepts", 3, 2), ("Idea Generation and Feasibility", 4, 2), ("Business Plan", 4, 3),
        ("Sources of Finance", 4, 3), ("MSMEs and Government Support", 3, 2)],
    "Business Ethics and CSR": [
        ("Ethical Theories", 4, 3), ("Ethics in Functional Areas", 4, 2), ("Corporate Governance", 4, 3),
        ("Corporate Social Responsibility", 4, 2)],
    "International Business": [
        ("Theories of International Trade", 5, 3), ("Modes of Entry", 4, 3), ("Foreign Exchange Markets", 5, 4),
        ("International Institutions", 3, 2), ("Global Business Strategy", 4, 3)],
    "Banking and Financial Services": [
        ("Indian Financial System", 4, 2), ("Commercial Banking", 4, 2), ("Reserve Bank of India", 4, 3),
        ("Financial Services and Markets", 5, 3), ("Digital Banking", 3, 2)],

    # ------------------------------------------------------------------ Law
    "Law of Contract": [
        ("Formation of Contract", 6, 3), ("Capacity and Free Consent", 6, 3), ("Void Agreements", 4, 3),
        ("Performance and Discharge", 5, 3), ("Remedies for Breach", 5, 4), ("Indemnity, Guarantee, Bailment and Agency", 7, 4),
        ("Specific Relief Act, 1963", 4, 3)],
    "Law of Torts": [
        ("Nature and Principles of Tort", 4, 2), ("Negligence", 6, 3), ("Nuisance and Trespass", 4, 3),
        ("Defamation", 4, 3), ("Strict and Absolute Liability", 4, 3), ("Vicarious Liability", 4, 3),
        ("Consumer Protection Law", 4, 2)],
    "Constitutional Law": [
        ("Preamble and Nature of the Constitution", 4, 2), ("Fundamental Rights", 10, 4),
        ("Directive Principles and Fundamental Duties", 4, 2), ("Union Executive and Parliament", 6, 3),
        ("Judiciary", 5, 3), ("Centre-State Relations", 5, 3), ("Emergency Provisions", 3, 3),
        ("Amendment and Basic Structure", 4, 4)],
    "Criminal Law (Bharatiya Nyaya Sanhita, 2023)": [
        ("General Principles and General Exceptions", 6, 4), ("Abetment and Criminal Conspiracy", 4, 3),
        ("Offences against the Human Body", 8, 4), ("Offences against Women and Children", 5, 3),
        ("Offences against Property", 6, 3), ("Offences against the State and Public Tranquillity", 4, 3)],
    "Criminal Procedure (Bharatiya Nagarik Suraksha Sanhita, 2023)": [
        ("Criminal Courts and Their Powers", 4, 3), ("Arrest and Bail", 6, 4), ("Investigation and FIR", 5, 3),
        ("Charge and Trial Procedures", 6, 4), ("Appeals, Revision and Reference", 4, 4)],
    "Law of Evidence (Bharatiya Sakshya Adhiniyam, 2023)": [
        ("Relevancy of Facts", 6, 4), ("Admissions and Confessions", 5, 4), ("Dying Declaration and Expert Opinion", 4, 3),
        ("Oral and Documentary Evidence", 5, 3), ("Burden of Proof and Presumptions", 4, 4),
        ("Examination of Witnesses", 4, 3)],
    "Civil Procedure Code": [
        ("Jurisdiction and Res Judicata", 6, 4), ("Pleadings, Plaint and Written Statement", 5, 3),
        ("Summons, Appearance and Trial", 5, 3), ("Judgment, Decree and Execution", 6, 4),
        ("Appeals, Review and Revision", 5, 4), ("Limitation Act, 1963", 4, 3)],
    "Family Law": [
        ("Hindu Marriage and Divorce", 6, 3), ("Hindu Succession and Adoption", 5, 3),
        ("Muslim Personal Law", 6, 3), ("Maintenance", 4, 3), ("Special Marriage Act and Other Laws", 4, 2)],
    "Jurisprudence": [
        ("Nature and Schools of Jurisprudence", 6, 4), ("Sources of Law", 5, 3), ("Rights and Duties", 4, 3),
        ("Ownership and Possession", 4, 4), ("Legal Personality", 3, 3), ("Liability", 4, 3)],
    "Property Law": [
        ("Transfer of Property: General Principles", 6, 4), ("Sale and Mortgage", 6, 4), ("Lease and Gift", 4, 3),
        ("Easements", 3, 3), ("Registration Act, 1908", 3, 2)],
    "Administrative Law": [
        ("Nature and Scope", 3, 2), ("Delegated Legislation", 4, 3), ("Principles of Natural Justice", 5, 3),
        ("Judicial Review of Administrative Action", 5, 4), ("Tribunals, Ombudsman and RTI", 4, 3)],
    "Labour Law": [
        ("Industrial Relations Code, 2020", 5, 3), ("Code on Wages, 2019", 4, 3), ("Code on Social Security, 2020", 4, 3),
        ("Occupational Safety, Health and Working Conditions Code, 2020", 4, 3), ("Trade Unions and Disputes", 4, 3)],
    "Public International Law": [
        ("Nature and Sources", 5, 3), ("States and Recognition", 4, 3), ("Law of Treaties", 4, 3),
        ("Law of the Sea", 4, 3), ("United Nations and International Court of Justice", 4, 3),
        ("Human Rights", 4, 2)],
    "Environmental Law": [
        ("Constitutional Provisions and Environment", 3, 2), ("Environment (Protection) Act, 1986", 4, 3),
        ("Water and Air Acts", 4, 3), ("Forest and Wildlife Laws", 4, 2), ("National Green Tribunal and Key Cases", 4, 3)],
    "Interpretation of Statutes": [
        ("Rules of Interpretation", 5, 3), ("Internal and External Aids", 4, 3), ("Interpretation of Penal and Taxing Statutes", 4, 4),
        ("General Clauses Act, 1897", 3, 2)],
    "Legal Methods and Legal Writing": [
        ("Sources and Classification of Law", 3, 2), ("Legal Research", 4, 2), ("Reading Judgments and Precedent", 4, 3),
        ("Legal Writing and Citation", 3, 2)],

    # ------------------------------------------------------------------ Engineering & computing
    "Engineering Mathematics I": [
        ("Differential Calculus", 7, 3), ("Integral Calculus", 7, 3), ("Matrices and Linear Algebra", 7, 3),
        ("Multivariable Calculus", 6, 4), ("Sequences and Series", 5, 3)],
    "Engineering Mathematics II": [
        ("Ordinary Differential Equations", 7, 4), ("Laplace Transforms", 6, 4), ("Fourier Series", 6, 4),
        ("Vector Calculus", 6, 4), ("Complex Variables", 6, 4)],
    "Probability and Statistics": [
        ("Probability Basics", 5, 3), ("Random Variables", 5, 3), ("Probability Distributions", 6, 4),
        ("Sampling and Estimation", 5, 4), ("Hypothesis Testing", 6, 4), ("Regression", 4, 3)],
    "Discrete Mathematics": [
        ("Sets, Relations and Functions", 5, 2), ("Logic and Proofs", 5, 3), ("Combinatorics", 6, 4),
        ("Graph Theory", 6, 4), ("Algebraic Structures", 5, 4)],
    "Engineering Physics": [
        ("Optics and Lasers", 6, 3), ("Quantum Mechanics", 7, 4), ("Semiconductors", 5, 3),
        ("Electromagnetic Theory", 6, 4), ("Oscillations and Waves", 5, 3)],
    "Engineering Chemistry": [
        ("Atomic Structure and Bonding", 5, 3), ("Electrochemistry and Corrosion", 5, 3), ("Water Technology", 4, 2),
        ("Polymers and Materials", 4, 2), ("Spectroscopy", 4, 3)],
    "Basic Electrical Engineering": [
        ("DC Circuits", 6, 3), ("AC Circuits", 7, 4), ("Transformers", 5, 3), ("Electrical Machines", 6, 4),
        ("Electrical Installations and Safety", 3, 2)],
    "Engineering Graphics": [
        ("Projections of Points and Lines", 6, 3), ("Projections of Planes and Solids", 7, 4),
        ("Sections and Development of Surfaces", 6, 4), ("Isometric Projections", 5, 3), ("Computer-Aided Drafting", 4, 2)],
    "Programming in C": [
        ("Basics, Data Types and Operators", 5, 2), ("Control Statements", 5, 2), ("Functions and Recursion", 6, 3),
        ("Arrays and Strings", 6, 3), ("Pointers", 7, 4), ("Structures and Unions", 5, 3), ("File Handling", 4, 3)],
    "Programming in Python": [
        ("Basics and Data Types", 4, 2), ("Control Flow and Functions", 5, 2), ("Lists, Tuples, Sets and Dictionaries", 6, 3),
        ("Object-Oriented Programming", 6, 3), ("Files and Exceptions", 4, 3), ("Modules and Libraries", 4, 2)],
    "Object-Oriented Programming (Java)": [
        ("Java Basics", 5, 2), ("Classes and Objects", 6, 3), ("Inheritance and Polymorphism", 6, 3),
        ("Interfaces and Packages", 5, 3), ("Exception Handling", 4, 3), ("Multithreading", 6, 4), ("Collections Framework", 5, 3)],
    "Data Structures": [
        ("Arrays and Complexity Analysis", 5, 3), ("Linked Lists", 6, 3), ("Stacks and Queues", 6, 3), ("Trees", 8, 4),
        ("Graphs", 8, 5), ("Hashing", 5, 4), ("Sorting and Searching", 7, 4)],
    "Design and Analysis of Algorithms": [
        ("Asymptotic Analysis", 5, 3), ("Divide and Conquer", 6, 4), ("Greedy Algorithms", 6, 4),
        ("Dynamic Programming", 8, 5), ("Graph Algorithms", 7, 5), ("NP-Completeness", 5, 5)],
    "Database Management Systems": [
        ("ER Model", 5, 2), ("Relational Model and Algebra", 6, 3), ("SQL", 7, 3), ("Normalization", 6, 4),
        ("Transactions and Concurrency Control", 6, 4), ("Indexing and Hashing", 5, 4)],
    "Operating Systems": [
        ("Processes and Threads", 6, 3), ("CPU Scheduling", 6, 3), ("Process Synchronization", 7, 4),
        ("Deadlocks", 5, 4), ("Memory Management", 7, 4), ("Virtual Memory", 5, 4), ("File Systems", 5, 3)],
    "Computer Networks": [
        ("Network Models (OSI and TCP/IP)", 5, 2), ("Physical and Data Link Layer", 6, 3), ("Network Layer and IP Addressing", 7, 4),
        ("Routing Algorithms", 6, 4), ("Transport Layer (TCP and UDP)", 6, 4), ("Application Layer", 5, 3)],
    "Computer Organization and Architecture": [
        ("Number Systems and Data Representation", 4, 2), ("Instruction Set Architecture", 6, 3),
        ("CPU Design and Pipelining", 7, 4), ("Memory Hierarchy and Cache", 6, 4), ("Input/Output Organization", 5, 3)],
    "Theory of Computation": [
        ("Finite Automata", 6, 4), ("Regular Expressions and Languages", 6, 4), ("Context-Free Grammars", 7, 4),
        ("Pushdown Automata", 6, 5), ("Turing Machines and Decidability", 7, 5)],
    "Software Engineering": [
        ("Software Process Models", 5, 2), ("Requirements Engineering", 5, 2), ("Software Design", 5, 3),
        ("Software Testing", 6, 3), ("Project Management and Estimation", 5, 3), ("Agile Methods", 4, 2)],
    "Web Technologies": [
        ("HTML and CSS", 5, 2), ("JavaScript", 6, 3), ("Server-Side Programming", 6, 3), ("Databases for the Web", 5, 3),
        ("Web Security Basics", 4, 3)],
    "Artificial Intelligence": [
        ("Intelligent Agents", 4, 2), ("Search Algorithms", 6, 4), ("Knowledge Representation", 5, 3),
        ("Probabilistic Reasoning", 6, 4), ("Introduction to Machine Learning", 6, 4)],
    "Digital Electronics": [
        ("Number Systems and Codes", 4, 2), ("Boolean Algebra and Logic Gates", 5, 3), ("Combinational Circuits", 6, 3),
        ("Sequential Circuits", 7, 4), ("Counters and Registers", 5, 3)],
    "Analog Electronics": [
        ("Diodes and Applications", 5, 3), ("BJT and FET Amplifiers", 7, 4), ("Feedback Amplifiers and Oscillators", 6, 4),
        ("Operational Amplifiers", 6, 4), ("Power Amplifiers", 4, 3)],
    "Signals and Systems": [
        ("Classification of Signals and Systems", 5, 3), ("Linear Time-Invariant Systems", 6, 4), ("Fourier Analysis", 7, 5),
        ("Laplace Transform Analysis", 6, 4), ("Z-Transform", 6, 4), ("Sampling", 4, 3)],
    "Network Analysis": [
        ("Network Theorems", 6, 3), ("Transient Analysis", 6, 4), ("Two-Port Networks", 5, 4),
        ("Resonance and Filters", 5, 3)],
    "Electromagnetic Theory": [
        ("Electrostatics", 6, 4), ("Magnetostatics", 6, 4), ("Maxwell's Equations", 6, 5), ("Wave Propagation", 6, 4),
        ("Transmission Lines", 6, 4)],
    "Communication Systems": [
        ("Amplitude Modulation", 6, 3), ("Frequency and Phase Modulation", 6, 4), ("Pulse Modulation", 5, 3),
        ("Digital Modulation", 6, 4), ("Noise in Communication", 5, 4)],
    "Microprocessors and Microcontrollers": [
        ("8085/8086 Architecture", 6, 3), ("Instruction Set and Assembly Programming", 7, 4), ("Interfacing", 6, 4),
        ("8051 Microcontroller", 6, 4)],
    "Control Systems": [
        ("Transfer Functions and Block Diagrams", 6, 3), ("Time Response Analysis", 6, 4), ("Stability and Routh Criterion", 5, 4),
        ("Root Locus", 6, 4), ("Frequency Response (Bode and Nyquist)", 7, 5)],
    "Engineering Mechanics": [
        ("Force Systems and Equilibrium", 6, 3), ("Friction", 4, 3), ("Centroid and Moment of Inertia", 5, 3),
        ("Kinematics", 5, 3), ("Kinetics and Work-Energy", 6, 4)],
    "Thermodynamics": [
        ("Basic Concepts and Zeroth Law", 4, 2), ("First Law of Thermodynamics", 6, 3), ("Second Law and Entropy", 7, 4),
        ("Properties of Pure Substances", 5, 3), ("Power and Refrigeration Cycles", 7, 4)],
    "Strength of Materials": [
        ("Simple Stresses and Strains", 5, 3), ("Shear Force and Bending Moment", 7, 4), ("Bending and Shear Stresses", 6, 4),
        ("Torsion", 5, 4), ("Deflection of Beams", 6, 4), ("Columns", 4, 3)],
    "Fluid Mechanics": [
        ("Fluid Properties and Statics", 5, 3), ("Fluid Kinematics", 5, 3), ("Fluid Dynamics and Bernoulli", 6, 4),
        ("Flow through Pipes", 6, 4), ("Dimensional Analysis", 4, 3), ("Boundary Layer Theory", 5, 4)],
    "Manufacturing Processes": [
        ("Casting", 5, 3), ("Forming Processes", 5, 3), ("Welding", 5, 3), ("Machining", 6, 3),
        ("Non-Conventional Machining", 4, 3)],
    "Theory of Machines": [
        ("Mechanisms and Kinematics", 6, 4), ("Cams", 5, 4), ("Gears and Gear Trains", 6, 4), ("Balancing", 5, 4),
        ("Vibrations", 6, 5)],
    "Machine Design": [
        ("Design Process and Materials", 4, 3), ("Design against Static and Fatigue Loads", 6, 4),
        ("Shafts, Keys and Couplings", 6, 4), ("Bearings", 5, 4), ("Gears and Springs", 6, 4)],
    "Heat Transfer": [
        ("Conduction", 6, 4), ("Convection", 6, 4), ("Radiation", 5, 4), ("Heat Exchangers", 6, 4)],

    # ------------------------------------------------------------------ Sciences & humanities
    "Physics": [
        ("Mechanics", 6, 3), ("Thermal Physics", 5, 3), ("Electricity and Magnetism", 7, 4), ("Waves and Optics", 6, 3),
        ("Modern Physics", 6, 4), ("Mathematical Physics", 6, 4)],
    "Chemistry": [
        ("Atomic Structure and Periodicity", 5, 3), ("Chemical Bonding", 5, 3), ("Organic Reaction Mechanisms", 7, 4),
        ("Thermodynamics and Kinetics", 6, 4), ("Coordination Chemistry", 5, 4), ("Spectroscopy", 5, 3)],
    "Mathematics": [
        ("Calculus", 7, 3), ("Linear Algebra", 7, 4), ("Real Analysis", 8, 5), ("Differential Equations", 6, 4),
        ("Abstract Algebra", 7, 5), ("Numerical Methods", 5, 3)],
    "Biology": [
        ("Cell Biology", 5, 2), ("Genetics", 6, 3), ("Molecular Biology", 6, 4), ("Ecology", 4, 2),
        ("Physiology", 6, 3), ("Evolution", 4, 2)],
    "Microeconomics": [
        ("Consumer Theory", 6, 3), ("Production and Costs", 5, 3), ("Perfect Competition", 4, 3),
        ("Monopoly and Imperfect Competition", 6, 4), ("Factor Markets", 4, 3), ("Welfare Economics", 4, 4)],
    "Macroeconomics": [
        ("National Income Accounting", 4, 2), ("Classical and Keynesian Theories", 6, 4), ("IS-LM Model", 6, 4),
        ("Money and Banking", 5, 3), ("Inflation and Unemployment", 5, 3), ("Economic Growth", 4, 3)],
    "Indian Economy": [
        ("Features of the Indian Economy", 3, 2), ("Agriculture", 4, 2), ("Industry and Services", 4, 2),
        ("Planning and Economic Reforms", 4, 3), ("Poverty, Unemployment and Inequality", 4, 2)],
    "Political Science": [
        ("Political Theory: Key Concepts", 5, 3), ("Indian Constitution and Government", 6, 3),
        ("Comparative Politics", 5, 3), ("International Relations", 5, 3), ("Indian Political Thought", 5, 3),
        ("Western Political Thought", 5, 4)],
    "History": [
        ("Ancient India", 6, 3), ("Medieval India", 6, 3), ("Modern India", 6, 3), ("Indian National Movement", 6, 3),
        ("World History", 6, 3)],
    "Sociology": [
        ("Introduction to Sociology", 4, 2), ("Sociological Thinkers", 6, 4), ("Social Stratification", 4, 3),
        ("Family, Marriage and Kinship", 4, 2), ("Social Change", 4, 3), ("Indian Society", 5, 3)],
    "Psychology": [
        ("Introduction and Methods", 4, 2), ("Biological Bases of Behaviour", 5, 3), ("Learning and Memory", 5, 3),
        ("Motivation and Emotion", 4, 3), ("Personality", 5, 3), ("Psychological Disorders", 5, 3)],
    "English Literature": [
        ("Poetry", 6, 3), ("Drama", 6, 3), ("Prose and the Novel", 6, 3), ("Literary Criticism", 6, 4),
        ("Indian Writing in English", 5, 3)],
    "Environmental Studies": [
        ("Natural Resources", 4, 2), ("Ecosystems and Biodiversity", 4, 2), ("Environmental Pollution", 4, 2),
        ("Social Issues and the Environment", 3, 2), ("Environmental Laws", 3, 2)],
}

# course -> subjects most students of that course take (in a typical order)
COURSES = {
    "MBA": ["Principles of Management", "Organisational Behaviour", "Managerial Economics", "Financial Accounting",
            "Management Accounting", "Business Statistics", "Marketing Management", "Financial Management",
            "Human Resource Management", "Operations Management", "Quantitative Techniques",
            "Business Research Methods", "Business Law", "Cost Accounting", "Strategic Management",
            "International Business", "Business Ethics and CSR", "Entrepreneurship Development",
            "Business Communication", "Banking and Financial Services"],
    "BBA": ["Principles of Management", "Business Economics", "Financial Accounting", "Business Statistics",
            "Business Communication", "Organisational Behaviour", "Marketing Management", "Human Resource Management",
            "Financial Management", "Cost Accounting", "Management Accounting", "Business Law", "Business Environment",
            "Operations Management", "Entrepreneurship Development", "International Business",
            "Strategic Management", "Environmental Studies"],
    "B.Com": ["Financial Accounting", "Corporate Accounting", "Cost Accounting", "Management Accounting",
              "Business Law", "Company Law", "Income Tax", "Goods and Services Tax (GST)", "Auditing",
              "Business Economics", "Business Statistics", "Financial Management", "Banking and Financial Services",
              "Principles of Management", "Marketing Management", "Business Communication", "Environmental Studies"],
    "LLB / BA LLB": ["Law of Contract", "Law of Torts", "Constitutional Law",
                     "Criminal Law (Bharatiya Nyaya Sanhita, 2023)",
                     "Criminal Procedure (Bharatiya Nagarik Suraksha Sanhita, 2023)",
                     "Law of Evidence (Bharatiya Sakshya Adhiniyam, 2023)", "Civil Procedure Code", "Family Law",
                     "Jurisprudence", "Property Law", "Administrative Law", "Company Law", "Labour Law",
                     "Public International Law", "Environmental Law", "Interpretation of Statutes",
                     "Legal Methods and Legal Writing", "Political Science", "Sociology", "History"],
    "B.Tech - First year (all branches)": ["Engineering Mathematics I", "Engineering Mathematics II",
                                           "Engineering Physics", "Engineering Chemistry",
                                           "Basic Electrical Engineering", "Engineering Graphics",
                                           "Programming in C", "Engineering Mechanics", "Environmental Studies"],
    "B.Tech - Computer Science": ["Data Structures", "Design and Analysis of Algorithms", "Database Management Systems",
                                  "Operating Systems", "Computer Networks", "Computer Organization and Architecture",
                                  "Theory of Computation", "Software Engineering", "Object-Oriented Programming (Java)",
                                  "Discrete Mathematics", "Probability and Statistics", "Digital Electronics",
                                  "Web Technologies", "Artificial Intelligence", "Programming in Python"],
    "B.Tech - Electronics & Communication": ["Analog Electronics", "Digital Electronics", "Signals and Systems",
                                             "Network Analysis", "Electromagnetic Theory", "Communication Systems",
                                             "Microprocessors and Microcontrollers", "Control Systems",
                                             "Probability and Statistics", "Engineering Mathematics II"],
    "B.Tech - Mechanical": ["Engineering Mechanics", "Thermodynamics", "Strength of Materials", "Fluid Mechanics",
                            "Manufacturing Processes", "Theory of Machines", "Machine Design", "Heat Transfer",
                            "Engineering Mathematics II", "Engineering Graphics"],
    "BCA": ["Programming in C", "Data Structures", "Database Management Systems", "Operating Systems",
            "Computer Networks", "Object-Oriented Programming (Java)", "Programming in Python", "Web Technologies",
            "Software Engineering", "Discrete Mathematics", "Computer Organization and Architecture",
            "Business Statistics", "Environmental Studies"],
    "B.Sc": ["Physics", "Chemistry", "Mathematics", "Biology", "Probability and Statistics", "Environmental Studies",
             "Programming in Python"],
    "BA": ["Microeconomics", "Macroeconomics", "Indian Economy", "Political Science", "History", "Sociology",
           "Psychology", "English Literature", "Environmental Studies"],
}

OTHER_COURSE = "Other / mixed"


def course_names():
    return list(COURSES) + [OTHER_COURSE]


def subjects_for_course(course):
    """Subjects of a course; 'Other / mixed' lists every subject in the library."""
    if course in COURSES:
        return list(COURSES[course])
    return sorted(SUBJECT_LIBRARY)


def chapters_for(subject):
    return list(SUBJECT_LIBRARY.get(subject, []))


def guess_course(text):
    """Map what the student typed at registration (e.g. 'mba', 'B.Com (Hons)', 'llb') to a course.
    Checks are ordered so that more specific names win (e.g. 'BA LLB' is law, not BA)."""
    raw = (text or "").lower()
    t = raw.replace(".", "").replace(" ", "").replace("-", "")
    words = raw.replace(".", " ").replace("(", " ").replace(")", " ").split()
    if not t:
        return OTHER_COURSE
    if "llb" in t or "law" in t:
        return "LLB / BA LLB"
    if "mba" in t or "pgdm" in t or ("master" in raw and "business" in raw):
        return "MBA"
    if "bba" in t or "bbm" in t or "businessadministration" in t:
        return "BBA"
    if "bcom" in t or "commerce" in t:
        return "B.Com"
    if "bca" in t or "mca" in t or "computerapplication" in t:
        return "BCA"
    is_be = bool(words) and (words[0] == "be" or (words[0] == "b" and len(words) > 1 and words[1] == "e"))
    if "btech" in t or "engineering" in raw or "technology" in raw or is_be:
        if "ece" in t or "electronics" in raw or "communication" in raw:
            return "B.Tech - Electronics & Communication"
        if "mech" in t:
            return "B.Tech - Mechanical"
        if "first" in raw or "1st" in raw:
            return "B.Tech - First year (all branches)"
        return "B.Tech - Computer Science"
    if "bsc" in t or "science" in raw:
        return "B.Sc"
    if t.startswith("ba") or "arts" in raw or "humanities" in raw:
        return "BA"
    return OTHER_COURSE
