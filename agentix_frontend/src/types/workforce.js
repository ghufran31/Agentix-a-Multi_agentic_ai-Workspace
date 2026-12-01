/**
 * @typedef {Object} Department
 * @property {number} id
 * @property {number} company
 * @property {string} name
 * @property {string|null} description
 * @property {string} created_at
 */

/**
 * @typedef {Object} Employee
 * @property {number} id
 * @property {number} department
 * @property {string} employee_code
 * @property {string} first_name
 * @property {string} last_name
 * @property {string|null} email
 * @property {string|null} phone
 * @property {string|null} address
 * @property {string|null} date_of_birth
 * @property {string} created_at
 */

/**
 * @typedef {Object} EmployeeAIProfile
 * @property {number} id
 * @property {string|null} job_title
 * @property {string|null} education
 * @property {string} experience_years
 * @property {string|null} performance_score
 * @property {string} availability_status
 * @property {string} current_workload
 * @property {string|null} previous_project_score
 * @property {number} completed_projects
 * @property {string} employment_status
 * @property {string} updated_at
 */

/**
 * @typedef {Object} Skill
 * @property {number} id
 * @property {number} company
 * @property {string} name
 * @property {string|null} category
 * @property {string|null} description
 * @property {string} created_at
 */

/**
 * @typedef {Object} EmployeeSkill
 * @property {number} id
 * @property {number} employee
 * @property {number} skill
 * @property {string|null} proficiency
 * @property {string} years_experience
 */

export {}