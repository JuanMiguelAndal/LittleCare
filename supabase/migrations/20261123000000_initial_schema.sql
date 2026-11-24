-- =============================================================================
-- LittleCare - Pediatric Healthcare Management System
-- Database Schema Migration (v0.1)
-- =============================================================================

-- Required Extensions
create extension if not exists pgcrypto;
create extension if not exists btree_gist;
create extension if not exists citext;

-- -----------------------------------------------------------------------------
-- Custom Enumerated Types
-- -----------------------------------------------------------------------------
create type user_role as enum ('parent', 'doctor', 'admin');
create type account_status as enum ('active', 'suspended', 'deactivated');
create type verification_status as enum ('pending', 'approved', 'rejected');
create type doctor_availability as enum ('active', 'on_leave');
create type consult_mode as enum ('in_clinic', 'video', 'chat');
create type appointment_status as enum ('pending', 'confirmed', 'in_progress', 'completed', 'declined', 'cancelled', 'no_show');
create type sex_type as enum ('male', 'female');
create type record_source as enum ('parent', 'doctor');
create type immunization_status as enum ('scheduled', 'given', 'skipped');
create type history_entry_type as enum ('condition', 'allergy', 'medication', 'surgery', 'hospitalization', 'family_history', 'note');
create type document_type as enum ('prescription', 'lab_result', 'other');
create type grant_scope as enum ('basic', 'full');
create type message_sender_role as enum ('parent', 'doctor');
create type ai_role as enum ('user', 'assistant');

-- -----------------------------------------------------------------------------
-- Identity & Profiles
-- -----------------------------------------------------------------------------
create table if not exists profiles (
    id uuid primary key references auth.users(id) on delete cascade,
    role user_role not null,
    first_name text not null,
    last_name text not null,
    email citext not null unique,
    mobile text, -- Normalized to E.164 (+639...)
    avatar_path text,
    status account_status not null default 'active',
    suspended_at timestamptz,
    suspended_by uuid references profiles(id),
    suspension_reason text,
    last_active_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index if not exists idx_profiles_role_status on profiles(role, status);

create table if not exists specialties (
    id serial primary key,
    name text not null unique,
    description text
);

create table if not exists doctor_profiles (
    user_id uuid primary key references profiles(id) on delete cascade,
    specialty_id int not null references specialties(id),
    prc_license_no text not null unique,
    clinic_phone text,
    primary_affiliation text,
    years_experience smallint check (years_experience between 0 and 70),
    consultation_modes consult_mode[] not null default '{in_clinic,video}',
    bio text,
    verification verification_status not null default 'pending',
    verified_at timestamptz,
    availability_status doctor_availability not null default 'active',
    is_publicly_listed boolean not null default true,
    slot_minutes smallint not null default 30 check (slot_minutes in (15, 20, 30, 45, 60)),
    created_at timestamptz not null default now()
);
create index if not exists idx_doctor_profiles_specialty on doctor_profiles(specialty_id) where verification = 'approved';

create table if not exists doctor_verification_applications (
    id uuid primary key default gen_random_uuid(),
    doctor_id uuid not null references doctor_profiles(user_id) on delete cascade,
    status verification_status not null default 'pending',
    submitted_at timestamptz not null default now(),
    reviewed_by uuid references profiles(id),
    reviewed_at timestamptz,
    rejection_reason text
);

create table if not exists doctor_verification_documents (
    id uuid primary key default gen_random_uuid(),
    application_id uuid not null references doctor_verification_applications(id) on delete cascade,
    doc_type text not null, -- 'prc_id', 'diploma', 'board_certificate', 'clinic_proof'
    storage_path text not null,
    uploaded_at timestamptz not null default now()
);

-- -----------------------------------------------------------------------------
-- Children & Multi-Child Guardianship
-- -----------------------------------------------------------------------------
create table if not exists children (
    id uuid primary key default gen_random_uuid(),
    first_name text not null,
    last_name text,
    birth_date date not null check (birth_date <= current_date),
    sex sex_type not null,
    photo_path text,
    birth_weight_kg numeric(4,2),
    birth_length_cm numeric(4,1),
    gestational_age_weeks smallint,
    blood_type text,
    archived_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists child_guardians (
    child_id uuid references children(id) on delete cascade,
    parent_id uuid references profiles(id) on delete cascade,
    relationship text, -- 'mother', 'father', 'guardian'
    is_primary boolean not null default false,
    created_at timestamptz not null default now(),
    primary key (child_id, parent_id)
);
create index if not exists idx_child_guardians_parent on child_guardians(parent_id);
create unique index if not exists uq_one_primary_guardian on child_guardians(child_id) where is_primary;

create table if not exists record_access_grants (
    id uuid primary key default gen_random_uuid(),
    child_id uuid not null references children(id) on delete cascade,
    doctor_id uuid not null references doctor_profiles(user_id) on delete cascade,
    scope grant_scope not null default 'basic',
    granted_by uuid not null references profiles(id),
    appointment_id uuid, -- Added constraint later
    granted_at timestamptz not null default now(),
    expires_at timestamptz,
    revoked_at timestamptz
);
create index if not exists idx_record_access_grants_doc_child on record_access_grants(doctor_id, child_id) where revoked_at is null;

-- -----------------------------------------------------------------------------
-- Growth Tracking & WHO Reference
-- -----------------------------------------------------------------------------
create table if not exists growth_measurements (
    id uuid primary key default gen_random_uuid(),
    child_id uuid not null references children(id) on delete cascade,
    measured_on date not null,
    weight_kg numeric(5,2) check (weight_kg between 0.3 and 40),
    length_cm numeric(5,1) check (length_cm between 25 and 150),
    head_circ_cm numeric(4,1) check (head_circ_cm between 20 and 65),
    bmi numeric(4,1) generated always as (
        case when weight_kg is not null and length_cm is not null
        then round(weight_kg / ((length_cm / 100.0) * (length_cm / 100.0)), 1)
        else null end
    ) stored,
    notes text,
    source record_source not null default 'parent',
    recorded_by uuid not null references profiles(id),
    appointment_id uuid,
    created_at timestamptz not null default now(),
    check (weight_kg is not null or length_cm is not null or head_circ_cm is not null)
);
create index if not exists idx_growth_measurements_child_date on growth_measurements(child_id, measured_on desc);

create table if not exists who_growth_reference (
    indicator text not null, -- 'weight_for_age' | 'length_for_age' | 'head_circ_for_age' | 'bmi_for_age'
    sex sex_type not null,
    age_days int not null,
    l numeric,
    m numeric,
    s numeric,
    primary key (indicator, sex, age_days)
);

-- -----------------------------------------------------------------------------
-- Immunization & Vaccines
-- -----------------------------------------------------------------------------
create table if not exists vaccines (
    id serial primary key,
    code text unique not null, -- 'BCG', 'HEPB', 'PENTA', 'OPV', 'IPV', 'PCV', 'MMR'
    name text not null,
    description text
);

create table if not exists vaccine_schedule (
    id serial primary key,
    vaccine_id int not null references vaccines(id),
    dose_number smallint not null,
    min_age_days int not null,
    recommended_age_days int not null,
    max_age_days int,
    source text not null, -- 'DOH-EPI' | 'PPS'
    unique (vaccine_id, dose_number, source)
);

create table if not exists immunizations (
    id uuid primary key default gen_random_uuid(),
    child_id uuid not null references children(id) on delete cascade,
    vaccine_id int not null references vaccines(id),
    dose_number smallint not null default 1,
    status immunization_status not null,
    scheduled_for date,
    administered_on date,
    administered_by text,
    facility text,
    lot_number text,
    batch_label text, -- e.g. "6-Month Vaccines"
    notes text,
    source record_source not null default 'parent',
    recorded_by uuid not null references profiles(id),
    verified_by_doctor uuid references doctor_profiles(user_id),
    created_at timestamptz not null default now(),
    unique (child_id, vaccine_id, dose_number)
);
create index if not exists idx_immunizations_child_status on immunizations(child_id, status);

-- -----------------------------------------------------------------------------
-- Checkups, Medical History & Documents
-- -----------------------------------------------------------------------------
create table if not exists checkups (
    id uuid primary key default gen_random_uuid(),
    child_id uuid not null references children(id) on delete cascade,
    checkup_type text not null,
    checkup_date date not null,
    provider_name text,
    doctor_id uuid references doctor_profiles(user_id),
    appointment_id uuid,
    summary text,
    findings text,
    source record_source not null default 'parent',
    recorded_by uuid not null references profiles(id),
    created_at timestamptz not null default now()
);
create index if not exists idx_checkups_child_date on checkups(child_id, checkup_date desc);

create table if not exists medical_history_entries (
    id uuid primary key default gen_random_uuid(),
    child_id uuid not null references children(id) on delete cascade,
    entry_type history_entry_type not null,
    title text not null,
    description text,
    onset_date date,
    resolved_date date,
    source record_source not null default 'parent',
    recorded_by uuid not null references profiles(id),
    created_at timestamptz not null default now()
);

create table if not exists medical_documents (
    id uuid primary key default gen_random_uuid(),
    child_id uuid not null references children(id) on delete cascade,
    doc_type document_type not null,
    title text not null,
    storage_path text not null,
    mime_type text not null,
    size_bytes int not null,
    checkup_id uuid references checkups(id) on delete set null,
    appointment_id uuid,
    uploaded_by uuid not null references profiles(id),
    created_at timestamptz not null default now()
);

-- -----------------------------------------------------------------------------
-- Scheduling & Appointments
-- -----------------------------------------------------------------------------
create table if not exists doctor_availability_rules (
    id uuid primary key default gen_random_uuid(),
    doctor_id uuid not null references doctor_profiles(user_id) on delete cascade,
    weekday smallint not null check (weekday between 0 and 6), -- 0 = Sunday
    start_time time not null,
    end_time time not null check (end_time > start_time),
    mode consult_mode -- null = all modes
);

create table if not exists doctor_time_blocks (
    id uuid primary key default gen_random_uuid(),
    doctor_id uuid not null references doctor_profiles(user_id) on delete cascade,
    starts_at timestamptz not null,
    ends_at timestamptz not null check (ends_at > starts_at),
    reason text,
    recurring_weekday smallint -- for recurring lunch breaks
);

create table if not exists appointments (
    id uuid primary key default gen_random_uuid(),
    child_id uuid not null references children(id),
    booked_by uuid not null references profiles(id),
    doctor_id uuid not null references doctor_profiles(user_id),
    reason text not null,
    parent_notes text,
    mode consult_mode not null,
    starts_at timestamptz not null,
    ends_at timestamptz not null check (ends_at > starts_at),
    status appointment_status not null default 'pending',
    decline_reason text,
    cancel_reason text,
    cancelled_by uuid references profiles(id),
    confirmed_at timestamptz,
    started_at timestamptz,
    completed_at timestamptz,
    room_ref text, -- Teleconsultation room ID / session reference
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    exclude using gist (doctor_id with =, tstzrange(starts_at, ends_at) with &&)
        where (status in ('confirmed', 'in_progress'))
);
create index if not exists idx_appointments_doc_time on appointments(doctor_id, starts_at);
create index if not exists idx_appointments_child_time on appointments(child_id, starts_at desc);
create index if not exists idx_appointments_booked_by on appointments(booked_by, status);

-- Add deferred foreign keys for appointments
alter table record_access_grants drop constraint if exists fk_grants_appointment;
alter table record_access_grants add constraint fk_grants_appointment foreign key (appointment_id) references appointments(id) on delete set null;

alter table growth_measurements drop constraint if exists fk_growth_appointment;
alter table growth_measurements add constraint fk_growth_appointment foreign key (appointment_id) references appointments(id) on delete set null;

alter table checkups drop constraint if exists fk_checkup_appointment;
alter table checkups add constraint fk_checkup_appointment foreign key (appointment_id) references appointments(id) on delete set null;

alter table medical_documents drop constraint if exists fk_docs_appointment;
alter table medical_documents add constraint fk_docs_appointment foreign key (appointment_id) references appointments(id) on delete set null;

-- -----------------------------------------------------------------------------
-- Consultation Notes
-- -----------------------------------------------------------------------------
create table if not exists consultation_notes (
    id uuid primary key default gen_random_uuid(),
    appointment_id uuid not null unique references appointments(id) on delete cascade,
    doctor_id uuid not null references doctor_profiles(user_id),
    child_id uuid not null references children(id),
    diagnosis text,
    recommendations text,
    follow_up_date date,
    private_notes text, -- Doctor-only confidential notes
    finalized_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists consultation_note_versions (
    id uuid primary key default gen_random_uuid(),
    note_id uuid not null references consultation_notes(id) on delete cascade,
    snapshot jsonb not null,
    edited_by uuid not null references profiles(id),
    edited_at timestamptz not null default now()
);

-- -----------------------------------------------------------------------------
-- Messaging & Conversations
-- -----------------------------------------------------------------------------
create table if not exists conversations (
    id uuid primary key default gen_random_uuid(),
    child_id uuid not null references children(id),
    parent_id uuid not null references profiles(id),
    doctor_id uuid not null references doctor_profiles(user_id),
    appointment_id uuid references appointments(id),
    created_at timestamptz not null default now(),
    unique (child_id, parent_id, doctor_id, appointment_id)
);

create table if not exists messages (
    id uuid primary key default gen_random_uuid(),
    conversation_id uuid not null references conversations(id) on delete cascade,
    sender_id uuid not null references profiles(id),
    sender_role message_sender_role not null,
    body text,
    attachment_path text,
    sent_at timestamptz not null default now(),
    read_at timestamptz
);
create index if not exists idx_messages_conv_sent on messages(conversation_id, sent_at);

-- -----------------------------------------------------------------------------
-- Reviews & Feedback
-- -----------------------------------------------------------------------------
create table if not exists doctor_reviews (
    id uuid primary key default gen_random_uuid(),
    appointment_id uuid not null unique references appointments(id),
    doctor_id uuid not null references doctor_profiles(user_id),
    parent_id uuid not null references profiles(id),
    rating smallint not null check (rating between 1 and 5),
    comment text,
    created_at timestamptz not null default now()
);

-- -----------------------------------------------------------------------------
-- AI Health Assistant
-- -----------------------------------------------------------------------------
create table if not exists ai_conversations (
    id uuid primary key default gen_random_uuid(),
    parent_id uuid not null references profiles(id) on delete cascade,
    child_id uuid references children(id) on delete set null,
    title text,
    created_at timestamptz not null default now(),
    deleted_at timestamptz
);

create table if not exists ai_messages (
    id uuid primary key default gen_random_uuid(),
    conversation_id uuid not null references ai_conversations(id) on delete cascade,
    role ai_role not null,
    content text not null,
    safety_flags jsonb,
    model text,
    feedback smallint,
    created_at timestamptz not null default now()
);

-- -----------------------------------------------------------------------------
-- Platform Notifications, Contact & Auditing
-- -----------------------------------------------------------------------------
create table if not exists notifications (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references profiles(id) on delete cascade,
    type text not null,
    title text not null,
    body text,
    entity_type text,
    entity_id uuid,
    read_at timestamptz,
    created_at timestamptz not null default now()
);
create index if not exists idx_notifications_user_unread on notifications(user_id, read_at, created_at desc);

create table if not exists contact_messages (
    id uuid primary key default gen_random_uuid(),
    full_name text not null,
    email citext not null,
    subject text not null,
    message text not null,
    status text not null default 'new',
    handled_by uuid references profiles(id),
    created_at timestamptz not null default now()
);

create table if not exists consent_records (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references profiles(id) on delete cascade,
    document text not null, -- 'privacy_policy' | 'terms' | 'doctor_certification'
    version text not null,
    accepted_at timestamptz not null default now(),
    ip inet
);

create table if not exists reports (
    id uuid primary key default gen_random_uuid(),
    report_type text not null,
    period_label text not null,
    params jsonb,
    storage_path text,
    format text, -- 'pdf' | 'csv' | 'xlsx'
    generated_by uuid not null references profiles(id),
    created_at timestamptz not null default now()
);

create table if not exists audit_logs (
    id bigint generated always as identity primary key,
    actor_id uuid references profiles(id),
    actor_role user_role,
    action text not null, -- e.g. 'child.read', 'verification.approve'
    entity_type text,
    entity_id uuid,
    child_id uuid,
    ip inet,
    user_agent text,
    metadata jsonb,
    created_at timestamptz not null default now()
);
create index if not exists idx_audit_logs_child on audit_logs(child_id, created_at desc);
create index if not exists idx_audit_logs_actor on audit_logs(actor_id, created_at desc);

-- -----------------------------------------------------------------------------
-- Enable Row Level Security (RLS) on all tables (Deny by default)
-- -----------------------------------------------------------------------------
alter table profiles enable row level security;
alter table specialties enable row level security;
alter table doctor_profiles enable row level security;
alter table doctor_verification_applications enable row level security;
alter table doctor_verification_documents enable row level security;
alter table children enable row level security;
alter table child_guardians enable row level security;
alter table record_access_grants enable row level security;
alter table growth_measurements enable row level security;
alter table who_growth_reference enable row level security;
alter table vaccines enable row level security;
alter table vaccine_schedule enable row level security;
alter table immunizations enable row level security;
alter table checkups enable row level security;
alter table medical_history_entries enable row level security;
alter table medical_documents enable row level security;
alter table doctor_availability_rules enable row level security;
alter table doctor_time_blocks enable row level security;
alter table appointments enable row level security;
alter table consultation_notes enable row level security;
alter table consultation_note_versions enable row level security;
alter table conversations enable row level security;
alter table messages enable row level security;
alter table doctor_reviews enable row level security;
alter table ai_conversations enable row level security;
alter table ai_messages enable row level security;
alter table notifications enable row level security;
alter table contact_messages enable row level security;
alter table consent_records enable row level security;
alter table reports enable row level security;
alter table audit_logs enable row level security;
