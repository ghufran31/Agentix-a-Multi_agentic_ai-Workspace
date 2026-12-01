import { useState } from "react"
import { Link } from "react-router-dom"
import {
  Plus,
  Users,
  Pencil,
  Trash2,
  Loader2,
  Mail,
  Phone,
  Briefcase,
  Search
} from "lucide-react"
import { toast } from "sonner"
import {
  useEmployees,
  useCreateEmployee,
  useUpdateEmployee,
  useDeleteEmployee,
  useDepartments,
  useCreateDepartment
} from "@/api/workforce"
import { useActiveCompany } from "@/api/companies"
import { DataTable } from "@/components/shared/DataTable"
import { EmptyState } from "@/components/shared/EmptyState"
import { Button } from "@/components/ui/Button"
import { Input } from "@/components/ui/Input"
import { Label } from "@/components/ui/Label"
import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter
} from "@/components/ui/Dialog"
import { ConfirmDialog } from "@/components/ui/ConfirmDialog"
import { RoleGate } from "@/components/auth/RoleGate"
import { useCreateEntry } from "@/lib/useCreateEntry"
import { WRITER_ROLES } from "@/lib/constants"
import { formatName } from "@/lib/utils"
import { Employees3D } from "@/components/3d/Employees3D"

function EmployeesPage() {
  const active = useActiveCompany()
  return <CompanyEmployees key={active.company?.id} company={active.company} membership={active.membership} />
}

function CompanyEmployees({ company, membership }) {

  const { data: employeeRows = [], isLoading } = useEmployees()
  const { data: departmentRows = [] } = useDepartments()
  const departments = departmentRows.filter((row) => row.company === company?.id)
  const departmentIds = new Set(departments.map((row) => row.id))
  const employees = employeeRows.filter((row) => departmentIds.has(row.department))

  const createEmployee = useCreateEmployee()
  const updateEmployee = useUpdateEmployee()
  const deleteEmployee = useDeleteEmployee()
  const createDepartment = useCreateDepartment()

  const [manualFormOpen, setIsFormOpen] = useState(false)
  const entry = useCreateEntry(company?.id)
  const canWrite = WRITER_ROLES.includes(membership?.role)
  const isFormOpen = canWrite && (manualFormOpen || entry.requested)

  function closeEmployeeForm() {
    setIsFormOpen(false)
    entry.dismiss()
  }
  const [editingEmp, setEditingEmp] = useState(null)
  const [deleteId, setDeleteId] = useState(null)
  const [search, setSearch] = useState("")

  const initialForm = {
    employee_code: "",
    first_name: "",
    last_name: "",
    email: "",
    phone: "",
    department: ""
  }

  const [form, setForm] = useState(initialForm)

  const getErrorMessage = (error) => {
    const data = error?.response?.data

    console.error("API ERROR:", JSON.stringify(data, null, 2) || error)

    if (!data) {
      return error?.message || "Something went wrong"
    }

    if (typeof data === "string") {
      return data
    }

    if (data.detail) {
      return data.detail
    }

    if (data.message) {
      return data.message
    }

    return Object.entries(data)
      .map(([key, value]) => {
        const message = Array.isArray(value)
          ? value.join(", ")
          : typeof value === "object"
            ? JSON.stringify(value)
            : value

        return `${key}: ${message}`
      })
      .join(" | ")
  }

  const handleAddDepartment = () => {
    if (!company?.id) {
      toast.error("Company not found")
      return
    }

    const name = window.prompt("Department name?")
    if (!name || !name.trim()) return

    createDepartment.mutate(
      { name: name.trim(), company: company.id },
      {
        onSuccess: (created) => {
          toast.success("Department created")
          // Auto-select the new department in the form
          if (created?.id) {
            setForm((prev) => ({ ...prev, department: String(created.id) }))
          }
        },
        onError: (error) => {
          toast.error(`Department not created: ${getErrorMessage(error)}`)
        }
      }
    )
  }

  const openCreate = () => {
    setEditingEmp(null)
    setForm({
      ...initialForm,
      department: departments[0]?.id
        ? String(departments[0].id)
        : ""
    })
    setIsFormOpen(true)
  }

  const openEdit = (emp) => {
    setEditingEmp(emp)

    setForm({
      employee_code: emp.employee_code || "",
      first_name: emp.first_name || "",
      last_name: emp.last_name || "",
      email: emp.email || "",
      phone: emp.phone || "",
      department: emp.department
        ? String(emp.department)
        : ""
    })

    setIsFormOpen(true)
  }

  const handleSubmit = (e) => {
    e.preventDefault()

    if (!form.first_name.trim() || !form.last_name.trim()) {
      toast.error("First and last name are required")
      return
    }

    if (!form.employee_code.trim()) {
      toast.error("Employee code is required")
      return
    }

    if (!company?.id) {
      toast.error("Company not found. Please create or select a company first.")
      return
    }

    if (!form.department) {
      toast.error("Select a department, or click “Add department” to create one.")
      return
    }

    const payload = {
      employee_code: form.employee_code.trim(),
      first_name: form.first_name.trim(),
      last_name: form.last_name.trim(),
      email: form.email.trim(),
      phone: form.phone.trim(),
      company: company.id,
      department: Number(form.department)
    }

    console.log("EMPLOYEE SUBMIT PAYLOAD:", payload)

    if (editingEmp) {
      updateEmployee.mutate(
        {
          id: editingEmp.id,
          ...payload
        },
        {
          onSuccess: () => {
            toast.success("Employee updated successfully")
            closeEmployeeForm()
            setEditingEmp(null)
          },
          onError: (error) => {
            toast.error(getErrorMessage(error))
          }
        }
      )
    } else {
      createEmployee.mutate(payload, {
        onSuccess: () => {
          toast.success("Employee created successfully")
          closeEmployeeForm()
          setForm(initialForm)
        },
        onError: (error) => {
          toast.error(getErrorMessage(error))
        }
      })
    }
  }

  const handleDelete = () => {
    if (!deleteId) return

    deleteEmployee.mutate(deleteId, {
      onSuccess: () => {
        toast.success("Employee deleted successfully")
        setDeleteId(null)
      },
      onError: (error) => {
        toast.error(getErrorMessage(error))
      }
    })
  }

  const filteredEmployees = employees.filter((emp) => {
    const name = formatName(
      emp.first_name || "",
      emp.last_name || ""
    ).toLowerCase()

    const code = (emp.employee_code || "").toLowerCase()

    return (
      name.includes(search.toLowerCase()) ||
      code.includes(search.toLowerCase())
    )
  })

  const columns = [
    {
      key: "name",
      header: "Employee",
      render: (emp) => (
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-full bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center text-white text-sm font-bold shrink-0 shadow-sm">
            {emp.first_name?.[0]}
            {emp.last_name?.[0]}
          </div>

          <div>
            <p className="font-semibold text-sm text-foreground">
              <Link to={`/workforce/employees/${emp.id}/profile`}
                className="rounded-sm hover:text-blue-600 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2">
                {formatName(emp.first_name, emp.last_name)}
              </Link>
            </p>
            <p className="text-xs text-muted-foreground">
              {emp.employee_code}
            </p>
          </div>
        </div>
      )
    },
    {
      key: "department_name",
      header: "Department",
      render: (emp) => {
        const dept = departments.find(
          (d) => String(d.id) === String(emp.department)
        )

        return (
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-700 text-xs font-medium border border-indigo-100 dark:bg-indigo-900/30 dark:text-indigo-300 dark:border-indigo-800">
            <Briefcase className="h-3 w-3 mr-1.5" />
            {dept?.name || "Unassigned"}
          </span>
        )
      }
    },
    {
      key: "email",
      header: "Contact",
      render: (emp) => (
        <div className="flex flex-col gap-1 text-xs">
          {emp.email && (
            <span className="flex items-center gap-1.5 text-muted-foreground">
              <Mail className="h-3 w-3" />
              {emp.email}
            </span>
          )}

          {emp.phone && (
            <span className="flex items-center gap-1.5 text-muted-foreground">
              <Phone className="h-3 w-3" />
              {emp.phone}
            </span>
          )}

          {!emp.email && !emp.phone && (
            <span className="text-muted-foreground">—</span>
          )}
        </div>
      )
    },
    {
      key: "actions",
      header: "",
      className: "w-[100px] text-right",
      render: (emp) => (
        <RoleGate companyId={company?.id}>
          <div className="flex items-center justify-end gap-1">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => openEdit(emp)}
              className="h-8 w-8 text-muted-foreground hover:text-foreground"
            >
              <Pencil className="h-3.5 w-3.5" />
            </Button>

            <Button
              variant="ghost"
              size="icon"
              onClick={() => setDeleteId(emp.id)}
              className="h-8 w-8 text-destructive hover:bg-destructive/10"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </Button>
          </div>
        </RoleGate>
      )
    }
  ]

  return (
    <div className="space-y-8 pb-10">

      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-slate-900 to-indigo-950 border border-white/5 shadow-xl h-[180px] flex items-center">

        <div className="absolute inset-0 z-0 opacity-80">
          <Employees3D />
        </div>

        <div className="absolute inset-0 bg-gradient-to-r from-[#0f172a]/90 to-transparent z-0" />

        <div className="relative z-10 px-8 flex flex-col md:flex-row items-start md:items-center justify-between w-full gap-4">

          <div>
            <h2 className="text-2xl font-black text-white mb-1 tracking-tight">
              Team Members
            </h2>

            <p className="text-sm text-slate-300 max-w-md">
              Manage your company's employees, their departments, and contact information.
            </p>
          </div>

          <div className="pointer-events-auto">
            <RoleGate companyId={company?.id}>
              <Button
                onClick={openCreate}
                className="bg-white text-slate-900 hover:bg-slate-200 border-0 shadow-lg font-semibold"
              >
                <Plus className="h-4 w-4 mr-2" />
                Add Employee
              </Button>
            </RoleGate>
          </div>

        </div>
      </div>

      <div className="space-y-4">

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">

          <div className="relative w-full max-w-sm">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />

            <Input
              placeholder="Search employees by name or code..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9 h-10 bg-background"
            />
          </div>

        </div>

        <DataTable
          columns={columns}
          data={filteredEmployees}
          loading={isLoading}
          emptyState={
            <EmptyState
              icon={Users}
              title="No employees found"
              description={
                search
                  ? "Try adjusting your search query."
                  : "Add your first employee to get started."
              }
              action={
                !search && (
                  <RoleGate companyId={company?.id}>
                    <Button onClick={openCreate}>
                      <Plus className="h-4 w-4 mr-2" />
                      Add Employee
                    </Button>
                  </RoleGate>
                )
              }
            />
          }
        />

      </div>

      <Dialog
        open={isFormOpen}
        onClose={() => {
          closeEmployeeForm()
          setEditingEmp(null)
        }}
        className="max-w-lg"
      >
        <DialogHeader>
          <DialogTitle>
            {editingEmp ? "Edit Employee" : "Add New Employee"}
          </DialogTitle>

          <DialogDescription>
            {editingEmp
              ? "Update this employee's details."
              : "Add a new team member to your workspace."}
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="space-y-4">

          <div className="grid grid-cols-2 gap-4">

            <div className="space-y-2">
              <Label>First Name *</Label>

              <Input
                value={form.first_name}
                onChange={(e) =>
                  setForm({ ...form, first_name: e.target.value })
                }
                placeholder="John"
                required
              />
            </div>

            <div className="space-y-2">
              <Label>Last Name *</Label>

              <Input
                value={form.last_name}
                onChange={(e) =>
                  setForm({ ...form, last_name: e.target.value })
                }
                placeholder="Doe"
                required
              />
            </div>

          </div>

          <div className="space-y-2">
            <Label>Employee Code *</Label>

            <Input
              value={form.employee_code}
              onChange={(e) =>
                setForm({ ...form, employee_code: e.target.value })
              }
              placeholder="EMP-005"
              required
            />
          </div>

          <div className="space-y-2">
            <Label>Department *</Label>

            <select
              value={form.department}
              onChange={(e) =>
                setForm({ ...form, department: e.target.value })
              }
              className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
            >
              <option value="">
                {departments.length
                  ? "Select department"
                  : "No departments yet"}
              </option>

              {departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>

            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleAddDepartment}
              disabled={createDepartment.isPending}
            >
              {createDepartment.isPending && (
                <Loader2 className="animate-spin h-3.5 w-3.5 mr-2" />
              )}
              + Add department
            </Button>
          </div>

          <div className="grid grid-cols-2 gap-4">

            <div className="space-y-2">
              <Label>Email</Label>

              <Input
                type="email"
                value={form.email}
                onChange={(e) =>
                  setForm({ ...form, email: e.target.value })
                }
                placeholder="john@company.com"
              />
            </div>

            <div className="space-y-2">
              <Label>Phone</Label>

              <Input
                value={form.phone}
                onChange={(e) =>
                  setForm({ ...form, phone: e.target.value })
                }
                placeholder="+1 555 000 0000"
              />
            </div>

          </div>

          <DialogFooter>

            <Button
              type="button"
              variant="outline"
              onClick={() => {
                closeEmployeeForm()
                setEditingEmp(null)
              }}
            >
              Cancel
            </Button>

            <Button
              type="submit"
              disabled={
                createEmployee.isPending ||
                updateEmployee.isPending
              }
            >
              {(createEmployee.isPending || updateEmployee.isPending) && (
                <Loader2 className="animate-spin h-4 w-4 mr-2" />
              )}

              {editingEmp ? "Save Changes" : "Add Employee"}
            </Button>

          </DialogFooter>

        </form>
      </Dialog>

      <ConfirmDialog
        open={!!deleteId}
        onClose={() => setDeleteId(null)}
        onConfirm={handleDelete}
        title="Delete Employee?"
        description="This action cannot be undone. All data associated with this employee will be permanently removed."
        confirmText="Delete"
        loading={deleteEmployee.isPending}
      />

    </div>
  )
}

export { EmployeesPage }
