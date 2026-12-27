CREATE TABLE IF NOT EXISTS customers (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, blocked BOOLEAN NOT NULL);
CREATE TABLE IF NOT EXISTS technicians (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS visits (
 day DATE NOT NULL, id INTEGER NOT NULL, customer INTEGER REFERENCES customers(id),
 original_hour INTEGER, original_tech INTEGER REFERENCES technicians(id),
 PRIMARY KEY(day,id), UNIQUE(day,customer));
CREATE TABLE IF NOT EXISTS waiting_list (
 day DATE NOT NULL, customer INTEGER REFERENCES customers(id), preferred_hour INTEGER,
 admitted BOOLEAN NOT NULL, PRIMARY KEY(day,customer));
CREATE TABLE IF NOT EXISTS responses (
 day DATE NOT NULL, visit INTEGER NOT NULL, attempt INTEGER NOT NULL, keypad TEXT,
 reply TEXT, outcome TEXT NOT NULL, PRIMARY KEY(day,visit,attempt),
 FOREIGN KEY(day,visit) REFERENCES visits(day,id));
CREATE TABLE IF NOT EXISTS schedule (
 day DATE NOT NULL, tech INTEGER REFERENCES technicians(id), start_hour INTEGER NOT NULL,
 visit INTEGER NOT NULL, status TEXT NOT NULL CHECK(status IN ('hold','dispatch')),
 reason TEXT NOT NULL, PRIMARY KEY(day,tech,start_hour), UNIQUE(day,visit),
 FOREIGN KEY(day,visit) REFERENCES visits(day,id));
