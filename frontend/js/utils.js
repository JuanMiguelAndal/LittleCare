/**
 * LittleCare Frontend Utilities Module
 * 
 * Clinical, formatting, query building, and defensive data helpers.
 */

/**
 * Computes Body Mass Index (BMI) for pediatric growth records.
 * Formula: weight_kg / (length_m ^ 2) rounded to 1 decimal place.
 * Exactly matches backend compute_bmi() in app/routes/records.py.
 * 
 * @param {number|string} weightKg - Child weight in kilograms
 * @param {number|string} lengthCm - Child length/height in centimeters
 * @returns {number|null} Computed BMI rounded to 1 decimal, or null if invalid
 */
export function computeBmi(weightKg, lengthCm) {
  if (weightKg === null || weightKg === undefined || lengthCm === null || lengthCm === undefined) {
    return null;
  }

  const w = parseFloat(weightKg);
  const l = parseFloat(lengthCm);

  if (isNaN(w) || isNaN(l) || w <= 0 || l <= 0) {
    return null;
  }

  const lengthM = l / 100.0;
  const bmi = w / (lengthM * lengthM);
  return Math.round(bmi * 10) / 10;
}

/**
 * Calculates a child's chronological age from birth date.
 * 
 * @param {string|Date} birthDate - YYYY-MM-DD string or Date object
 * @param {string|Date} [targetDate=new Date()] - Reference date (defaults to now)
 * @returns {object} { years, months, days, totalMonths, label }
 */
export function calculateAge(birthDate, targetDate = new Date()) {
  if (!birthDate) {
    return { years: 0, months: 0, days: 0, totalMonths: 0, label: 'Unknown' };
  }

  const birth = new Date(birthDate);
  const target = new Date(targetDate);

  if (isNaN(birth.getTime()) || isNaN(target.getTime()) || target < birth) {
    return { years: 0, months: 0, days: 0, totalMonths: 0, label: '0 days' };
  }

  let years = target.getFullYear() - birth.getFullYear();
  let months = target.getMonth() - birth.getMonth();
  let days = target.getDate() - birth.getDate();

  if (days < 0) {
    months -= 1;
    // Days in previous month
    const prevMonth = new Date(target.getFullYear(), target.getMonth(), 0);
    days += prevMonth.getDate();
  }

  if (months < 0) {
    years -= 1;
    months += 12;
  }

  const totalMonths = years * 12 + months;

  // Formulate human-friendly label
  let label = '';
  if (years === 0 && months === 0) {
    label = `${days} day${days === 1 ? '' : 's'}`;
  } else if (years === 0) {
    label = `${months} month${months === 1 ? '' : 's'}`;
    if (days > 0 && months < 3) {
      label += ` ${days}d`;
    }
  } else if (years < 3) {
    label = `${years} yr${years === 1 ? '' : 's'}`;
    if (months > 0) {
      label += ` ${months} mo`;
    }
  } else {
    label = `${years} years`;
  }

  return { years, months, days, totalMonths, label };
}

/**
 * Client-Side Age Group Filter for Doctor Patient Roster.
 * Required because backend GET /doctor/patients omits age_group handling (ISSUE-02).
 * 
 * Supported keys:
 * - '0-6m': Infants under 6 months
 * - '6-12m': Infants 6 to 12 months
 * - '1-3y': Toddlers 1 to 3 years
 * - '3y+': Children 3 years and older
 * 
 * @param {Array<object>} patients - Array of patient objects with birth_date
 * @param {string} groupKey - Filter group key
 * @returns {Array<object>} Filtered patients array
 */
export function filterPatientsByAgeGroup(patients, groupKey) {
  if (!Array.isArray(patients) || !groupKey || groupKey === 'all') {
    return patients || [];
  }

  return patients.filter((patient) => {
    if (!patient.birth_date) return false;
    const { totalMonths } = calculateAge(patient.birth_date);

    switch (groupKey) {
      case '0-6m':
        return totalMonths < 6;
      case '6-12m':
        return totalMonths >= 6 && totalMonths < 12;
      case '1-3y':
        return totalMonths >= 12 && totalMonths < 36;
      case '3y+':
        return totalMonths >= 36;
      default:
        return true;
    }
  });
}

/**
 * Builds a clean URL query string from a parameters object.
 * Strips null, undefined, and empty string values.
 * 
 * @param {object} params - Key-value map of parameters
 * @returns {string} URL query string with leading '?' or empty string
 */
export function buildQueryString(params = {}) {
  if (!params || typeof params !== 'object') return '';

  const queryParts = [];
  for (const [key, value] of Object.entries(params)) {
    if (value !== null && value !== undefined && value !== '') {
      queryParts.push(`${encodeURIComponent(key)}=${encodeURIComponent(value)}`);
    }
  }

  return queryParts.length > 0 ? `?${queryParts.join('&')}` : '';
}

/**
 * Defensive pagination metadata extractor.
 * Handles both standardized paginated envelopes ({ data, meta })
 * and unpaginated bare arrays ({ data }).
 * 
 * @param {object} response - LittleCare API response
 * @returns {object} { items, page, pageSize, total, totalPages, isLastPage }
 */
export function extractPagination(response) {
  const items = (response && Array.isArray(response.data)) ? response.data : [];
  const meta = (response && response.meta) || {};

  const page = typeof meta.page === 'number' ? meta.page : 1;
  const pageSize = typeof meta.page_size === 'number' ? meta.page_size : items.length;
  const total = typeof meta.total === 'number' ? meta.total : items.length;
  const totalPages = pageSize > 0 ? Math.max(1, Math.ceil(total / pageSize)) : 1;
  const isLastPage = page >= totalPages;

  return {
    items,
    page,
    pageSize,
    total,
    totalPages,
    isLastPage,
    counts: meta.counts || null // Present on /appointments
  };
}

/**
 * Formats a date string into readable Philippine standard formats.
 * 
 * @param {string|Date} dateInput - ISO date or Date instance
 * @param {'short'|'medium'|'long'|'iso'} [style='medium']
 * @returns {string} Formatted date string
 */
export function formatDate(dateInput, style = 'medium') {
  if (!dateInput) return '—';

  const date = new Date(dateInput);
  if (isNaN(date.getTime())) return String(dateInput);

  if (style === 'iso') {
    return date.toISOString().split('T')[0];
  }

  const options = {
    short: { month: 'numeric', day: 'numeric', year: '2-digit' },
    medium: { month: 'short', day: 'numeric', year: 'numeric' },
    long: { month: 'long', day: 'numeric', year: 'numeric', weekday: 'short' }
  }[style] || { month: 'short', day: 'numeric', year: 'numeric' };

  return date.toLocaleDateString('en-PH', options);
}

/**
 * Formats user-facing error messages from an ApiError or generic Error.
 * Parses validation field details if available.
 * 
 * @param {Error|object} error - The caught error
 * @returns {string} User-ready error explanation
 */
export function extractErrorMessage(error) {
  if (!error) return 'An unexpected error occurred.';

  // If specific validation details exist (e.g. { details: { email: 'Invalid email' } })
  if (error.details && typeof error.details === 'object' && Object.keys(error.details).length > 0) {
    const detailMessages = Object.entries(error.details)
      .map(([field, msg]) => `${field}: ${msg}`)
      .join(', ');
    return `${error.message || 'Validation error'} (${detailMessages})`;
  }

  if (error.code === 'UNVERIFIED_DOCTOR') {
    return 'Your doctor account is pending review. An administrator must verify your credentials before you can access clinical features.';
  }

  if (error.code === 'FORBIDDEN') {
    return 'You do not have permission to access this resource or perform this action.';
  }

  if (error.code === 'NOT_FOUND') {
    return 'The requested record or child profile could not be found.';
  }

  return error.message || 'Request failed. Please try again.';
}

/**
 * Vaccine status badge descriptor.
 * 
 * @param {'given'|'due'|'overdue'|'upcoming'|'due_soon'} status
 * @returns {object} { label, badgeClass, icon }
 */
export function getVaccineStatusBadge(status) {
  switch (status) {
    case 'given':
      return { label: 'Administered', badgeClass: 'badge-success', icon: 'check-circle' };
    case 'due':
      return { label: 'Due Now', badgeClass: 'badge-primary', icon: 'clock' };
    case 'due_soon':
      return { label: 'Due Soon', badgeClass: 'badge-warning', icon: 'alert-triangle' };
    case 'overdue':
      return { label: 'Overdue', badgeClass: 'badge-danger', icon: 'alert-circle' };
    case 'upcoming':
      return { label: 'Upcoming', badgeClass: 'badge-secondary', icon: 'calendar' };
    default:
      return { label: status || 'Pending', badgeClass: 'badge-light', icon: 'help-circle' };
  }
}

/**
 * Appointment status badge descriptor.
 * 
 * @param {'pending'|'confirmed'|'in_progress'|'completed'|'cancelled'} status
 * @returns {object} { label, badgeClass }
 */
export function getAppointmentStatusBadge(status) {
  switch (status) {
    case 'pending':
      return { label: 'Pending Approval', badgeClass: 'badge-warning' };
    case 'confirmed':
      return { label: 'Confirmed', badgeClass: 'badge-primary' };
    case 'in_progress':
      return { label: 'In Progress', badgeClass: 'badge-info' };
    case 'completed':
      return { label: 'Completed', badgeClass: 'badge-success' };
    case 'cancelled':
      return { label: 'Cancelled', badgeClass: 'badge-danger' };
    default:
      return { label: status || 'Unknown', badgeClass: 'badge-secondary' };
  }
}

/**
 * Creates a debounced function that delays invoking func until after wait milliseconds.
 * 
 * @param {Function} func - Function to debounce
 * @param {number} [wait=300] - Delay in milliseconds
 * @returns {Function} Debounced function
 */
export function debounce(func, wait = 300) {
  let timeout;
  return function executedFunction(...args) {
    const later = () => {
      clearTimeout(timeout);
      func(...args);
    };
    clearTimeout(timeout);
    timeout = setTimeout(later, wait);
  };
}
