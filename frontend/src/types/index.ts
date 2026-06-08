export interface User {
  id?: string;
  email: string;
  firstName?: string;
  lastName?: string;
  name?: string;
  phone?: string;
  role?: 'member' | 'staff' | 'admin';
  isonboarded?: boolean;
  mustChangePassword?: boolean;
  address?: string;
  avatarUrl?: string;
}

export interface SignUpData {
  email: string;
  password: string;
  firstName: string;
  lastName: string;
  name?: string;
  phone?: string;
  address?: string;
}




export interface Pagination {
  page: number;
  limit: number;
  totalRecords: number;
  totalPages: number;
}




