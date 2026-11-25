/* Role-specific navigation. Sidebar items are fixed by the product design: do not add items here.
   Settings and sign out live in the profile dropdown. Paths are relative to the site root. */
window.LC_NAV = {
  parent: [
    { key: 'dashboard',     label: 'Dashboard',      icon: 'table-cells-large', href: 'parent/dashboard.html' },
    { key: 'health-records', label: 'Health Records', icon: 'clipboard-list',    href: 'parent/health-records.html' },
    { key: 'find-doctors',  label: 'Find Doctors',   icon: 'stethoscope',       href: 'parent/find-doctors.html' },
    { key: 'consultations', label: 'Consultations',  icon: 'comments',          href: 'parent/consultations.html' },
  ],
  doctor: [
    { key: 'dashboard',     label: 'Dashboard',      icon: 'table-cells-large', href: 'doctor/dashboard.html' },
    { key: 'appointments',  label: 'Appointments',   icon: 'calendar-check',    href: 'doctor/appointments.html' },
    { key: 'patients',      label: 'Patients',       icon: 'users',             href: 'doctor/patients.html' },
    { key: 'consultations', label: 'Consultations',  icon: 'comments',          href: 'doctor/consultations.html' },
    { key: 'schedule',      label: 'Schedule',       icon: 'calendar-days',     href: 'doctor/schedule.html' },
  ],
  admin: [
    { key: 'dashboard',     label: 'Dashboard',      icon: 'table-cells-large', href: 'admin/dashboard.html' },
    { key: 'users',         label: 'Users',          icon: 'users',             href: 'admin/users.html' },
    { key: 'doctors',       label: 'Doctors',        icon: 'stethoscope',       href: 'admin/doctors.html' },
    { key: 'verifications', label: 'Verifications',  icon: 'shield-halved',     href: 'admin/verifications.html' },
    { key: 'consultations', label: 'Consultations',  icon: 'comments',          href: 'admin/consultations.html' },
    { key: 'reports',       label: 'Reports',        icon: 'chart-column',      href: 'admin/reports.html' },
  ],
};
