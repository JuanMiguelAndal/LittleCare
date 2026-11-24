-- =============================================================================
-- LittleCare - Seed Data
-- Pediatric Specialties & Philippine Immunization Schedule (DOH-EPI / PPS)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Pediatric Specialties
-- -----------------------------------------------------------------------------
insert into specialties (name, description) values
    ('General Pediatrics', 'Comprehensive medical care for infants, children, and adolescents.'),
    ('Neonatology', 'Specialized care for newborns, premature infants, and high-risk deliveries.'),
    ('Pediatric Cardiology', 'Diagnosis and treatment of heart conditions and congenital cardiac anomalies in children.'),
    ('Developmental Pediatrics', 'Evaluation and support for child developmental milestones, behavior, and learning.'),
    ('Pediatric Pulmonology', 'Management of respiratory diseases, asthma, and chronic lung conditions in children.'),
    ('Pediatric Infectious Disease', 'Treatment of complex viral, bacterial, and tropical pediatric infections.'),
    ('Pediatric Gastroenterology', 'Specialized digestive, hepatic, and pediatric nutritional care.'),
    ('Pediatric Endocrinology', 'Hormonal, growth disorders, and juvenile diabetes management.')
on conflict (name) do nothing;

-- -----------------------------------------------------------------------------
-- 2. Standard Vaccines (Philippine National Immunization Program & PPS)
-- -----------------------------------------------------------------------------
insert into vaccines (code, name, description) values
    ('BCG', 'Bacillus Calmette–Guérin Vaccine', 'Protects infants against severe tuberculosis and tuberculous meningitis.'),
    ('HEPB', 'Hepatitis B Vaccine', 'Prevents hepatitis B infection and chronic liver disease; given at birth.'),
    ('PENTA', 'Pentavalent Vaccine (DTP-HepB-Hib)', 'Combined protection against Diphtheria, Tetanus, Pertussis, Hepatitis B, and Haemophilus influenzae type b.'),
    ('OPV', 'Oral Poliovirus Vaccine', 'Protects against poliomyelitis transmission.'),
    ('IPV', 'Inactivated Polio Vaccine', 'Injectable protection against poliovirus serotypes.'),
    ('PCV', 'Pneumococcal Conjugate Vaccine', 'Protects against Streptococcus pneumoniae causing pneumonia and meningitis.'),
    ('MMR', 'Measles, Mumps, Rubella Vaccine', 'Prevents measles, mumps, and rubella viral infections.'),
    ('ROTA', 'Rotavirus Vaccine', 'Protects against severe rotaviral gastroenteritis and dehydration.'),
    ('VAR', 'Varicella (Chickenpox) Vaccine', 'Protects against chickenpox infection.'),
    ('HEPA', 'Hepatitis A Vaccine', 'Prevents acute viral hepatitis A.')
on conflict (code) do nothing;

-- -----------------------------------------------------------------------------
-- 3. Philippine Vaccine Recommended Schedule
-- Ages in days: Birth=0, 6 wks=42, 10 wks=70, 14 wks=98, 9 mos=270, 12 mos=365
-- -----------------------------------------------------------------------------
insert into vaccine_schedule (vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source)
select id, 1, 0, 0, 30, 'DOH-EPI' from vaccines where code = 'BCG'
on conflict do nothing;

insert into vaccine_schedule (vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source)
select id, 1, 0, 0, 1, 'DOH-EPI' from vaccines where code = 'HEPB'
on conflict do nothing;

insert into vaccine_schedule (vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source)
select id, 1, 42, 42, 90, 'DOH-EPI' from vaccines where code = 'PENTA'
on conflict do nothing;

insert into vaccine_schedule (vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source)
select id, 2, 70, 70, 120, 'DOH-EPI' from vaccines where code = 'PENTA'
on conflict do nothing;

insert into vaccine_schedule (vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source)
select id, 3, 98, 98, 150, 'DOH-EPI' from vaccines where code = 'PENTA'
on conflict do nothing;

insert into vaccine_schedule (vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source)
select id, 1, 42, 42, 90, 'DOH-EPI' from vaccines where code = 'OPV'
on conflict do nothing;

insert into vaccine_schedule (vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source)
select id, 2, 70, 70, 120, 'DOH-EPI' from vaccines where code = 'OPV'
on conflict do nothing;

insert into vaccine_schedule (vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source)
select id, 3, 98, 98, 150, 'DOH-EPI' from vaccines where code = 'OPV'
on conflict do nothing;

insert into vaccine_schedule (vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source)
select id, 1, 98, 98, 180, 'DOH-EPI' from vaccines where code = 'IPV'
on conflict do nothing;

insert into vaccine_schedule (vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source)
select id, 1, 42, 42, 90, 'DOH-EPI' from vaccines where code = 'PCV'
on conflict do nothing;

insert into vaccine_schedule (vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source)
select id, 2, 70, 70, 120, 'DOH-EPI' from vaccines where code = 'PCV'
on conflict do nothing;

insert into vaccine_schedule (vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source)
select id, 3, 98, 98, 150, 'DOH-EPI' from vaccines where code = 'PCV'
on conflict do nothing;

insert into vaccine_schedule (vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source)
select id, 1, 270, 270, 365, 'DOH-EPI' from vaccines where code = 'MMR'
on conflict do nothing;

insert into vaccine_schedule (vaccine_id, dose_number, min_age_days, recommended_age_days, max_age_days, source)
select id, 2, 365, 365, 450, 'DOH-EPI' from vaccines where code = 'MMR'
on conflict do nothing;
