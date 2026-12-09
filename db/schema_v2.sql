DROP schema public CASCADE; 
CREATE SCHEMA public;

CREATE TYPE status1 AS ENUM ('active', 'deload', 'completed');
CREATE TYPE set_type1 as ENUM ('warmup', 'working');
CREATE TYPE equipment as ENUM('barbell', 'dumbell', 'machine', 'cable', 'bodyweight');
CREATE TYPE volume AS ENUM ('low volume', 'high volume');
CREATE TYPE muscle_group AS ENUM ('chest','legs','shoulders','back','abs','arms');
CREATE TYPE modality AS ENUM ('house','gym','calisthenics','mix','crossfit');
CREATE TYPE ownedd AS ENUM ('global','custom');
CREATE TYPE gender AS ENUM ('male','female');

CREATE TABLE IF NOT EXISTS users (
	user_id serial PRIMARY KEY,
	email TEXT UNIQUE NOT null, 
	pass_hash TEXT NOT null,
	creation TIMESTAMP NOT null
);

INSERT INTO users (email,pass_hash,creation) VALUES ('mail','pass',now());

CREATE TABLE IF NOT EXISTS user_profiles (
user_id int REFERENCES users (user_id) PRIMARY KEY,
bw_kg decimal NOT NULL,
height_cm int NOT NULL,
gender gender NOT NULL,
age int NOT NULL,
experience_level int,
training_goal text,
weekly_freq int,
preferred_modality modality,
preferred_volume volume,
group_focus muscle_group[],
injuries text[]
);




CREATE TABLE IF NOT EXISTS exercises (
    exercise_id serial primary key,
    exercise_name varchar(50) NOT null,
    user_id int REFERENCES users (user_id) ,
    primary_muscle_group varchar(50) not null,
    secondary_muscle_groups VARCHAR(50)[],
    equipment_type equipment,
    default_load_increment decimal check(default_load_increment > 0),
    training_modality modality[],
    body_impact text[] NOT NULL,
    owner_flag ownedd NOT NULL,
    CONSTRAINT id_not_null check((owner_flag <> 'custom') OR (user_id IS NOT NULL)),
    CONSTRAINT id_must_null check((owner_flag <> 'global') OR (user_id IS NULL)),
    UNIQUE (owner_flag,exercise_name,user_id)
);


create unique index UNIQUE_exercise on exercises (owner_flag,exercise_name)
where owner_flag = 'global';



CREATE TABLE IF NOT EXISTS mesocycles (
    meso_name varchar(50) NOT null,
    meso_id serial PRIMARY KEY ,
    starting_date TIMESTAMP not null,
    ending_date TIMESTAMP,
    current_status status1 not NULL,
    user_id int REFERENCES users (user_id) NOT NULL,
    training_duration int GENERATED ALWAYS AS ((EXTRACT(days FROM (ending_date - starting_date)) / 7)::int) STORED,
	unique(meso_name, USER_id)
    );



create unique index unique_active_status on mesocycles (current_status,user_id)
where current_status = 'active';



CREATE TABLE IF NOT EXISTS workout_templates (
    temp_id serial primary key,
	temp_name varchar(50) not NULL,
	user_id int REFERENCES users(user_id),
	owner_flag ownedd NOT NULL,
	CONSTRAINT id_not_null check( (owner_flag <> 'custom') OR (user_id IS NOT NULL)),
	CONSTRAINT id_must_null check( (owner_flag <> 'global') OR (user_id IS NULL)),
	unique(owner_flag,user_id,temp_name)
);



create unique index UNIQUE_template on workout_templates (owner_flag,temp_name)
where owner_flag = 'global';

create table if not exists template_exercises (
	temp_id int references workout_templates (temp_id),
	exercise_id int references exercises(exercise_id),
	work_sets int not null check (work_sets > 0),
	exercise_order int not null check (exercise_order > 0),
	min_reps int not null check (min_reps > 0),
	max_reps int not null check (max_reps >= min_reps),
	primary key (temp_id, exercise_id),
	unique (temp_id,exercise_order)
);


CREATE TABLE IF NOT EXISTS work_session (
    session_id serial primary key,
    temp_id int references workout_templates (temp_id),
    session_date TIMESTAMP not null,
    meso_id int references mesocycles (meso_id),
    curr_bw decimal not null check (curr_bw > 0),
    user_id int REFERENCES users (user_id) NOT null,
    unique(session_id,user_id)
);



CREATE TABLE IF NOT EXISTS logged_sets (
    session_id int references work_session (session_id),
    exercise_id int references exercises (exercise_id),
    set_order int not null check(set_order > 0),
    set_type set_type1 not null,
    weight_kg decimal not null check (weight_kg >= 0),
    reps int not null check (reps >0),
    rir int NULL CHECK (rir BETWEEN 0 AND 5),
    primary key (session_id,exercise_id,set_order)
);


CREATE TABLE IF NOT EXISTS mesocycle_checkins(
	user_id int REFERENCES users (user_id) NOT null,
	fatigue_level int CHECK (FATIGUE_LEVEL  BETWEEN 1 AND 10),
	meso_id int REFERENCES mesocycles (meso_id) NOT null,
	curr_week int CHECK (curr_week BETWEEN 1 AND 8),
	PRIMARY KEY (user_id,meso_id,curr_week),
	UNIQUE(user_id,meso_id,curr_week)
);



CREATE TABLE IF NOT EXISTS user_exercise_baselines (
	user_id int REFERENCES users(user_id),
	exercise_id int NOT null REFERENCES exercises (exercise_id) NOT null,
	base_e1rm decimal,
	e1rm decimal NOT NULL,
	PRIMARY KEY (user_id,exercise_id)
);

create index logging on logged_sets (exercise_id, session_id);
CREATE INDEX idx_session_meso_date ON work_session (meso_id, session_date DESC);
