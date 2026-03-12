"use client";

import React, { useState, useEffect } from "react";
import {
  Plus,
  Search as SearchIcon,
  MoreHorizontal,
  Edit,
  Trash2,
  Loader2,
  Search,
  Download,
  Upload,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";

import { SidebarHeaderBar } from "@/components/ui/SidebarHeaderBar";
import GlobalPaginationFunction from "@/components/pagination-global";

import toast from "react-hot-toast";
import { ProjectExperience, ProjectExperienceInput, projectExperienceService } from "@/services/projExperienceService";
import ProjectExperienceForm from "./ProjExperienceForm";
import CSVImportDialog from "../CSVImportDialog";
import { renderSortIcon } from "@/lib/utils";

export default function ProjExperiencePage() {
  const [users, setUsers] = useState<ProjectExperience[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [importLoading, setImportLoading] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");
  const [page, setPage] = useState(1);
  const [rowsPerPage, setRowsPerPage] = useState(5);
  const [isDialogOpen, setIsDialogOpen] = useState(false);
  const [isImportOpen, setIsImportOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [submitting, setSubmitting] = useState(false);
  const [sortBy, setSortBy] = useState("project_name");
  const [orderBy, setOrderBy] = useState<"asc" | "desc">("desc");

  const totalPages = Math.ceil(total / rowsPerPage);

  const fetchUsers = async (pageNumber: number, query: string, limit: number, sort: string = sortBy, order: string = orderBy) => {
    setLoading(true);
    try {
      const response = await projectExperienceService.getAll({
        skip: (pageNumber - 1) * limit,
        limit,
        search: query,
        sortBy: sort,
        orderBy: order,
      });

      setUsers(response.data || []);
      setTotal(response.total || 0);
    } catch (error) {
      toast.error("Gagal memuat data");
      setUsers([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchUsers(page, searchTerm, rowsPerPage, sortBy, orderBy);
  }, [page, rowsPerPage, sortBy, orderBy]);

  const handleImport = () => {
    setIsImportOpen(true);
  };

  const handleSearch = () => {
    setPage(1);
    fetchUsers(1, searchTerm, rowsPerPage, sortBy, orderBy);
  };

  const handleSort = (column: string) => {
    let newOrderBy = orderBy;
    let newSortBy = sortBy;
    if (sortBy === column) {
      newOrderBy = orderBy === "asc" ? "desc" : "asc";
      setOrderBy(newOrderBy);
    } else {
      newSortBy = column;
      newOrderBy = "asc";
      setSortBy(newSortBy);
      setOrderBy(newOrderBy);
    }
    fetchUsers(page, searchTerm, rowsPerPage, newSortBy, newOrderBy);
  };


  const openEdit = (user: ProjectExperienceInput) => {
    setEditing(user);
    setIsDialogOpen(true);
  };

  const handleDelete = async (id: number) => {
    try {
      await projectExperienceService.delete(id);
      await fetchUsers(page, searchTerm, rowsPerPage);
      toast.success("Entry berhasil dihapus!");
    } catch (error) {
      toast.error("Gagal menghapus Entry");
    }
  };

  const handleSubmit = async (data: ProjectExperienceInput) => {
    setSubmitting(true);
    try {
      if (editing) {
        await projectExperienceService.update(editing.id, data);
        toast.success("Manager diperbarui!");
      } else {
        await projectExperienceService.create(data);
        toast.success("Manager dibuat!");
      }

      setIsDialogOpen(false);
      setEditing(null);

      await fetchUsers(page, searchTerm, rowsPerPage);
    } catch (error: any) {
      toast.error(error.detail || "Gagal menyimpan Entry");
    } finally {
      setSubmitting(false);
    }
  };

  async function handleExport() {
    try {
      const response = await projectExperienceService.export();
      const url = window.URL.createObjectURL(response.data);
      const link = document.createElement("a");
      link.href = url;
      const fileName =
        response.headers["content-disposition"]?.split("filename=")[1] ??
        "export.xlsx";
      link.setAttribute("download", fileName.replace(/"/g, ""));
      document.body.appendChild(link);
      link.click();
      link.remove();
      toast.success("Data berhasil di-download");
    } catch (err: any) {
      toast.error(err.message || "Gagal melakukan export");
    }
  }

  return (
    <div className="flex w-full flex-1 min-w-0">
      <div className="flex flex-1 flex-col space-y-4 md:space-y-6 min-w-0">
        <CSVImportDialog
          isOpen={isImportOpen}
          onClose={() => setIsImportOpen(false)}
          onFileUpload={async (file: any) => {
            setImportLoading(true);
            try {
              await projectExperienceService.uploadItem(file);
              
              toast.success("File berhasil diunggah");
            } catch (error: any) {
              const serverMsg = error.message || "File upload failed";
              toast.error(serverMsg);
            } finally {
              setImportLoading(false);
              fetchUsers(page, searchTerm, rowsPerPage);
            }
          }}
          isUploading={importLoading}
        />

        <SidebarHeaderBar
          showToggle={true}
          title="Project Experience Management"
          rightContent={
            <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
              <DialogTrigger asChild>
                <Button onClick={() => setIsDialogOpen(true)} className="w-full sm:w-auto">
                  <Plus className="mr-2 h-4 w-4" />
                  <span className="hidden sm:inline">Tambah Projek</span>
                  <span className="sm:hidden">Tambah</span>
                </Button>
              </DialogTrigger>

              <DialogContent className="max-w-[95vw] sm:max-w-[425px] md:max-w-[600px]">
                <DialogHeader>
                  <DialogTitle>
                    {editing ? "Edit Projek" : "Tambah Projek Baru"}
                  </DialogTitle>
                </DialogHeader>

                <ProjectExperienceForm
                  initialData={editing ?? undefined}
                  editing={!!editing}
                  onSubmit={handleSubmit}
                />
              </DialogContent>
            </Dialog>
          }
        />

        {/* Search and Action Buttons */}
        <div className="flex flex-col gap-3 sm:flex-row sm:justify-between">
          {/* Search Section */}
          <div className="flex flex-col gap-2 sm:flex-row sm:gap-2">
            <div className="relative w-full sm:max-w-sm">
              <Search className="absolute left-2 top-1/2 -translate-y-1/2 text-muted-foreground h-4 w-4" />
              <Input
                placeholder="Cari Project..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleSearch()}
                className="pl-7 w-full"
              />
            </div>
            <Button onClick={handleSearch} disabled={loading} className="w-full sm:w-auto">
              <SearchIcon className="mr-2 h-4 w-4" /> Cari
            </Button>
          </div>

          {/* Import/Export Buttons */}
          <div className="flex gap-2">
            <Button  
                variant="outline" 
              onClick={handleImport} 
              disabled={loading}
              className="flex-1 sm:flex-none"
            >
              <Upload className="mr-2 h-4 w-4" />
              <span className="hidden sm:inline">Import XLSX</span>
              <span className="sm:hidden">Import</span>
            </Button>

            <Button 
          
              onClick={handleExport} 
              disabled={loading}
              className="flex-1 sm:flex-none"
            >
              <Download className="mr-2 h-4 w-4" />
              <span className="hidden sm:inline">Export XLSX</span>
              <span className="sm:hidden">Export</span>
            </Button>
          </div>
        </div>

        {/* Table with proper scroll container */}
        <div className="rounded-md border min-w-0">
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                 <TableHead className="whitespace-nowrap cursor-pointer select-none hover:bg-muted/50 transition-colors" onClick={() => handleSort("no_sales_order")}>
  <div className="flex w-full justify-between">No Sales Order <span>{renderSortIcon("no_sales_order", sortBy, orderBy)}</span></div>
</TableHead>

<TableHead className="whitespace-nowrap cursor-pointer select-none hover:bg-muted/50 transition-colors" onClick={() => handleSort("customer_name")}>
  <div className="flex w-full justify-between">Customer <span>{renderSortIcon("customer_name", sortBy, orderBy)}</span></div>
</TableHead>

<TableHead className="whitespace-nowrap cursor-pointer select-none hover:bg-muted/50 transition-colors" onClick={() => handleSort("project_name")}>
  <div className="flex w-full justify-between">Project Name <span>{renderSortIcon("project_name", sortBy, orderBy)}</span></div>
</TableHead>

<TableHead className="whitespace-nowrap cursor-pointer select-none hover:bg-muted/50 transition-colors" onClick={() => handleSort("project_year")}>
  <div className="flex w-full justify-between">Year <span>{renderSortIcon("project_year", sortBy, orderBy)}</span></div>
</TableHead>

<TableHead className="whitespace-nowrap cursor-pointer select-none hover:bg-muted/50 transition-colors" onClick={() => handleSort("category")}>
  <div className="flex w-full justify-between">Category <span>{renderSortIcon("category", sortBy, orderBy)}</span></div>
</TableHead>

<TableHead className="whitespace-nowrap cursor-pointer select-none hover:bg-muted/50 transition-colors" onClick={() => handleSort("consulting_manager_id")}>
  <div className="flex w-full justify-between">Consulting Manager <span>{renderSortIcon("consulting_manager_id", sortBy, orderBy)}</span></div>
</TableHead>
                  <TableHead className="text-right whitespace-nowrap">Aksi</TableHead>
                </TableRow>
              </TableHeader>

              <TableBody>
                {loading ? (
                  <TableRow>
                    <TableCell colSpan={7} className="text-center py-8">
                      <Loader2 className="animate-spin mx-auto h-6 w-6" />
                    </TableCell>
                  </TableRow>
                ) : users.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={7} className="text-center py-8">
                      Tidak ada data
                    </TableCell>
                  </TableRow>
                ) : (
                  users.map((u: ProjectExperience, index) => (
                    <TableRow key={index}>
                      <TableCell className="whitespace-nowrap">{u.no_sales_order}</TableCell>
                      <TableCell className="whitespace-nowrap">{u.customer_name}</TableCell>
                      <TableCell className="whitespace-nowrap">{u.project_name}</TableCell>
                      <TableCell className="whitespace-nowrap">{u.project_year}</TableCell>
                      <TableCell className="whitespace-nowrap">{u.category}</TableCell>
                      <TableCell className="whitespace-nowrap">{u.consulting_manager_name ?? "-"}</TableCell>

                      <TableCell className="text-right whitespace-nowrap">
                        <DropdownMenu>
                          <DropdownMenuTrigger asChild>
                            <Button variant="ghost" className="h-8 w-8 p-0">
                              <MoreHorizontal className="h-4 w-4" />
                            </Button>
                          </DropdownMenuTrigger>

                          <DropdownMenuContent align="end">
                            <DropdownMenuItem onClick={() => openEdit(u)}>
                              <Edit className="mr-2 h-4 w-4" />
                              Edit
                            </DropdownMenuItem>

                            <DropdownMenuItem
                              className="text-red-600"
                              onClick={() => handleDelete(u.id)}
                            >
                              <Trash2 className="mr-2 h-4 w-4" />
                              Hapus
                            </DropdownMenuItem>
                          </DropdownMenuContent>
                        </DropdownMenu>
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </div>
        </div>

        <GlobalPaginationFunction
          page={page}
          total={total}
          totalPages={totalPages}
          rowsPerPage={rowsPerPage}
          handleRowsPerPageChange={setRowsPerPage}
          handlePageChange={setPage}
        />
      </div>
    </div>
  );
}