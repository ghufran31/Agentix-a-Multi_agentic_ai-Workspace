/**
 * @typedef {Object} Company
 * @property {number} id
 * @property {number} created_by_user
 * @property {string} name
 * @property {string|null} industry
 * @property {string|null} description
 * @property {string|null} email
 * @property {string|null} phone
 * @property {string|null} address
 * @property {string} created_at
 */

/**
 * @typedef {Object} CompanyMember
 * @property {number} id
 * @property {Object} user
 * @property {number} user.id
 * @property {string} user.username
 * @property {string} user.email
 * @property {string} user.first_name
 * @property {string} user.last_name
 * @property {string} role
 * @property {string} created_at
 */

export {}