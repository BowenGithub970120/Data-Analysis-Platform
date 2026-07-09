export type Json = string | number | boolean | null | { [key: string]: Json | undefined } | Json[]

export type Database = {
  // Allows to automatically instantiate createClient with right options
  // instead of createClient<Database, { PostgrestVersion: 'XX' }>(URL, KEY)
  __InternalSupabase: {
    PostgrestVersion: '14.1'
  }
  public: {
    Tables: {
      ai_chat_history: {
        Row: {
          content: string
          conversation_id: string
          created_at: string
          id: string
          role: string
        }
        Insert: {
          content: string
          conversation_id: string
          created_at?: string
          id?: string
          role: string
        }
        Update: {
          content?: string
          conversation_id?: string
          created_at?: string
          id?: string
          role?: string
        }
        Relationships: []
      }
      app_users: {
        Row: {
          address: string | null
          auth_user_id: string | null
          avatar: string | null
          create_time: string | null
          dept_id: string | null
          des: string | null
          id: string
          nick_name: string | null
          remark: string | null
          role_id: string | null
          roles: Json | null
          status: string | null
          tags: string[] | null
          update_time: string | null
          user_email: string
          user_gender: string | null
          user_name: string
          user_phone: string | null
        }
        Insert: {
          address?: string | null
          auth_user_id?: string | null
          avatar?: string | null
          create_time?: string | null
          dept_id?: string | null
          des?: string | null
          id?: string
          nick_name?: string | null
          remark?: string | null
          role_id?: string | null
          roles?: Json | null
          status?: string | null
          tags?: string[] | null
          update_time?: string | null
          user_email: string
          user_gender?: string | null
          user_name: string
          user_phone?: string | null
        }
        Update: {
          address?: string | null
          auth_user_id?: string | null
          avatar?: string | null
          create_time?: string | null
          dept_id?: string | null
          des?: string | null
          id?: string
          nick_name?: string | null
          remark?: string | null
          role_id?: string | null
          roles?: Json | null
          status?: string | null
          tags?: string[] | null
          update_time?: string | null
          user_email?: string
          user_gender?: string | null
          user_name?: string
          user_phone?: string | null
        }
        Relationships: [
          {
            foreignKeyName: 'app_users_role_id_fkey'
            columns: ['role_id']
            isOneToOne: false
            referencedRelation: 'roles'
            referencedColumns: ['id']
          },
          {
            foreignKeyName: 'fk_app_users_dept'
            columns: ['dept_id']
            isOneToOne: false
            referencedRelation: 'departments'
            referencedColumns: ['id']
          }
        ]
      }
      attachment: {
        Row: {
          bucket_name: string | null
          business_id: string | null
          create_time: string | null
          description: string | null
          file_name: string
          file_path: string
          file_size: number | null
          file_type: string | null
          id: string
          mime_type: string | null
          module: string | null
          status: string | null
          storage_type: string | null
          update_time: string | null
          user_email: string | null
          user_id: string | null
        }
        Insert: {
          bucket_name?: string | null
          business_id?: string | null
          create_time?: string | null
          description?: string | null
          file_name: string
          file_path: string
          file_size?: number | null
          file_type?: string | null
          id?: string
          mime_type?: string | null
          module?: string | null
          status?: string | null
          storage_type?: string | null
          update_time?: string | null
          user_email?: string | null
          user_id?: string | null
        }
        Update: {
          bucket_name?: string | null
          business_id?: string | null
          create_time?: string | null
          description?: string | null
          file_name?: string
          file_path?: string
          file_size?: number | null
          file_type?: string | null
          id?: string
          mime_type?: string | null
          module?: string | null
          status?: string | null
          storage_type?: string | null
          update_time?: string | null
          user_email?: string | null
          user_id?: string | null
        }
        Relationships: []
      }
      attachments: {
        Row: {
          created_at: string
          id: string
          mime_type: string | null
          object_name: string | null
          origin_name: string | null
          size_byte: number | null
          suffix: string | null
          url: string | null
        }
        Insert: {
          created_at?: string
          id?: string
          mime_type?: string | null
          object_name?: string | null
          origin_name?: string | null
          size_byte?: number | null
          suffix?: string | null
          url?: string | null
        }
        Update: {
          created_at?: string
          id?: string
          mime_type?: string | null
          object_name?: string | null
          origin_name?: string | null
          size_byte?: number | null
          suffix?: string | null
          url?: string | null
        }
        Relationships: []
      }
      departments: {
        Row: {
          create_time: string | null
          created_at: string | null
          created_by: string | null
          dept_code: string | null
          dept_name: string
          description: string | null
          email: string | null
          enabled: boolean | null
          id: string
          leader: string | null
          parent_id: string | null
          phone: string | null
          sort: number | null
          status: string | null
          update_time: string | null
          updated_at: string | null
          updated_by: string | null
        }
        Insert: {
          create_time?: string | null
          created_at?: string | null
          created_by?: string | null
          dept_code?: string | null
          dept_name: string
          description?: string | null
          email?: string | null
          enabled?: boolean | null
          id?: string
          leader?: string | null
          parent_id?: string | null
          phone?: string | null
          sort?: number | null
          status?: string | null
          update_time?: string | null
          updated_at?: string | null
          updated_by?: string | null
        }
        Update: {
          create_time?: string | null
          created_at?: string | null
          created_by?: string | null
          dept_code?: string | null
          dept_name?: string
          description?: string | null
          email?: string | null
          enabled?: boolean | null
          id?: string
          leader?: string | null
          parent_id?: string | null
          phone?: string | null
          sort?: number | null
          status?: string | null
          update_time?: string | null
          updated_at?: string | null
          updated_by?: string | null
        }
        Relationships: []
      }
      dict: {
        Row: {
          code: string
          color: string | null
          create_time: string | null
          i18n_scope: string | null
          id: string
          label: string
          remark: string | null
          sort: number | null
          status: string | null
          type_id: string
          update_time: string | null
          value: string
        }
        Insert: {
          code: string
          color?: string | null
          create_time?: string | null
          i18n_scope?: string | null
          id?: string
          label: string
          remark?: string | null
          sort?: number | null
          status?: string | null
          type_id: string
          update_time?: string | null
          value: string
        }
        Update: {
          code?: string
          color?: string | null
          create_time?: string | null
          i18n_scope?: string | null
          id?: string
          label?: string
          remark?: string | null
          sort?: number | null
          status?: string | null
          type_id?: string
          update_time?: string | null
          value?: string
        }
        Relationships: [
          {
            foreignKeyName: 'dict_type_id_fkey'
            columns: ['type_id']
            isOneToOne: false
            referencedRelation: 'dict_type'
            referencedColumns: ['id']
          }
        ]
      }
      dict_items: {
        Row: {
          code: string
          color: string | null
          create_by: string | null
          created_at: string
          i18n: string | null
          i18n_scope: string | null
          id: string
          label: string | null
          name: string
          remark: string | null
          sort: number
          status: string
          type_id: string | null
          update_by: string | null
          updated_at: string
          value: string | null
        }
        Insert: {
          code: string
          color?: string | null
          create_by?: string | null
          created_at?: string
          i18n?: string | null
          i18n_scope?: string | null
          id?: string
          label?: string | null
          name: string
          remark?: string | null
          sort?: number
          status?: string
          type_id?: string | null
          update_by?: string | null
          updated_at?: string
          value?: string | null
        }
        Update: {
          code?: string
          color?: string | null
          create_by?: string | null
          created_at?: string
          i18n?: string | null
          i18n_scope?: string | null
          id?: string
          label?: string | null
          name?: string
          remark?: string | null
          sort?: number
          status?: string
          type_id?: string | null
          update_by?: string | null
          updated_at?: string
          value?: string | null
        }
        Relationships: [
          {
            foreignKeyName: 'dict_items_type_id_fkey'
            columns: ['type_id']
            isOneToOne: false
            referencedRelation: 'dict_types'
            referencedColumns: ['id']
          }
        ]
      }
      dict_type: {
        Row: {
          code: string
          create_time: string | null
          id: string
          name: string
          remark: string | null
          status: string | null
          update_time: string | null
        }
        Insert: {
          code: string
          create_time?: string | null
          id?: string
          name: string
          remark?: string | null
          status?: string | null
          update_time?: string | null
        }
        Update: {
          code?: string
          create_time?: string | null
          id?: string
          name?: string
          remark?: string | null
          status?: string | null
          update_time?: string | null
        }
        Relationships: []
      }
      dict_types: {
        Row: {
          code: string
          created_at: string
          id: string
          name: string
          remark: string | null
          status: string
          updated_at: string
        }
        Insert: {
          code: string
          created_at?: string
          id?: string
          name: string
          remark?: string | null
          status?: string
          updated_at?: string
        }
        Update: {
          code?: string
          created_at?: string
          id?: string
          name?: string
          remark?: string | null
          status?: string
          updated_at?: string
        }
        Relationships: []
      }
      ip_whitelist: {
        Row: {
          create_time: string | null
          created_by: string | null
          description: string | null
          enabled: boolean | null
          id: string
          ip_address: string
          update_time: string | null
          updated_by: string | null
          user_email: string | null
        }
        Insert: {
          create_time?: string | null
          created_by?: string | null
          description?: string | null
          enabled?: boolean | null
          id?: string
          ip_address: string
          update_time?: string | null
          updated_by?: string | null
          user_email?: string | null
        }
        Update: {
          create_time?: string | null
          created_by?: string | null
          description?: string | null
          enabled?: boolean | null
          id?: string
          ip_address?: string
          update_time?: string | null
          updated_by?: string | null
          user_email?: string | null
        }
        Relationships: []
      }
      login_logs: {
        Row: {
          fail_reason: string | null
          id: string
          ip_address: string
          login_status: string
          login_time: string | null
          user_agent: string | null
          user_email: string
          user_id: string | null
        }
        Insert: {
          fail_reason?: string | null
          id?: string
          ip_address: string
          login_status: string
          login_time?: string | null
          user_agent?: string | null
          user_email: string
          user_id?: string | null
        }
        Update: {
          fail_reason?: string | null
          id?: string
          ip_address?: string
          login_status?: string
          login_time?: string | null
          user_agent?: string | null
          user_email?: string
          user_id?: string | null
        }
        Relationships: []
      }
      online_users: {
        Row: {
          created_at: string | null
          id: string
          ip_address: string | null
          last_active_time: string | null
          login_time: string | null
          session_id: string | null
          status: string | null
          updated_at: string | null
          user_agent: string | null
          user_email: string | null
          user_id: string | null
          user_name: string | null
        }
        Insert: {
          created_at?: string | null
          id?: string
          ip_address?: string | null
          last_active_time?: string | null
          login_time?: string | null
          session_id?: string | null
          status?: string | null
          updated_at?: string | null
          user_agent?: string | null
          user_email?: string | null
          user_id?: string | null
          user_name?: string | null
        }
        Update: {
          created_at?: string | null
          id?: string
          ip_address?: string | null
          last_active_time?: string | null
          login_time?: string | null
          session_id?: string | null
          status?: string | null
          updated_at?: string | null
          user_agent?: string | null
          user_email?: string | null
          user_id?: string | null
          user_name?: string | null
        }
        Relationships: []
      }
      operation_logs: {
        Row: {
          created_at: string | null
          execution_time: number | null
          id: string
          ip_address: string | null
          module: string | null
          operation_desc: string | null
          operation_type: string | null
          request_method: string | null
          request_params: string | null
          request_url: string | null
          response_message: string | null
          response_status: number | null
          user_agent: string | null
          user_email: string | null
          user_id: string | null
          user_name: string | null
        }
        Insert: {
          created_at?: string | null
          execution_time?: number | null
          id?: string
          ip_address?: string | null
          module?: string | null
          operation_desc?: string | null
          operation_type?: string | null
          request_method?: string | null
          request_params?: string | null
          request_url?: string | null
          response_message?: string | null
          response_status?: number | null
          user_agent?: string | null
          user_email?: string | null
          user_id?: string | null
          user_name?: string | null
        }
        Update: {
          created_at?: string | null
          execution_time?: number | null
          id?: string
          ip_address?: string | null
          module?: string | null
          operation_desc?: string | null
          operation_type?: string | null
          request_method?: string | null
          request_params?: string | null
          request_url?: string | null
          response_message?: string | null
          response_status?: number | null
          user_agent?: string | null
          user_email?: string | null
          user_id?: string | null
          user_name?: string | null
        }
        Relationships: []
      }
      profit_analysis_drafts: {
        Row: {
          created_at: string
          form_data: Json
          id: string
          title: string
          updated_at: string
          user_id: string | null
        }
        Insert: {
          created_at?: string
          form_data?: Json
          id?: string
          title?: string
          updated_at?: string
          user_id?: string | null
        }
        Update: {
          created_at?: string
          form_data?: Json
          id?: string
          title?: string
          updated_at?: string
          user_id?: string | null
        }
        Relationships: []
      }
      profit_analysis_records: {
        Row: {
          created_at: string
          form_data: Json
          id: string
          result: Json | null
          title: string
          updated_at: string
          user_id: string | null
        }
        Insert: {
          created_at?: string
          form_data?: Json
          id?: string
          result?: Json | null
          title?: string
          updated_at?: string
          user_id?: string | null
        }
        Update: {
          created_at?: string
          form_data?: Json
          id?: string
          result?: Json | null
          title?: string
          updated_at?: string
          user_id?: string | null
        }
        Relationships: []
      }
      roles: {
        Row: {
          create_time: string | null
          description: string | null
          enabled: boolean | null
          id: string
          role_code: string
          role_name: string
          role_type: string
          update_time: string | null
        }
        Insert: {
          create_time?: string | null
          description?: string | null
          enabled?: boolean | null
          id?: string
          role_code: string
          role_name: string
          role_type: string
          update_time?: string | null
        }
        Update: {
          create_time?: string | null
          description?: string | null
          enabled?: boolean | null
          id?: string
          role_code?: string
          role_name?: string
          role_type?: string
          update_time?: string | null
        }
        Relationships: []
      }
      iam_permissions: {
        Row: {
          id: string
          code: string
          domain: string
          resource: string
          action: string
          method: string
          path: string
          name: string | null
          enabled: boolean
          source_file: string | null
          source_line: number | null
          created_at: string | null
          updated_at: string | null
        }
        Insert: {
          id?: string
          code: string
          domain: string
          resource: string
          action: string
          method: string
          path: string
          name?: string | null
          enabled?: boolean
          source_file?: string | null
          source_line?: number | null
          created_at?: string | null
          updated_at?: string | null
        }
        Update: {
          id?: string
          code?: string
          domain?: string
          resource?: string
          action?: string
          method?: string
          path?: string
          name?: string | null
          enabled?: boolean
          source_file?: string | null
          source_line?: number | null
          created_at?: string | null
          updated_at?: string | null
        }
        Relationships: []
      }
      sys_menu: {
        Row: {
          component: string | null
          create_time: string | null
          created_at: string | null
          created_by: string | null
          id: string
          meta: Json | null
          name: string
          parent_id: string | null
          path: string
          sort: number | null
          status: number | null
          type: string | null
          update_time: string | null
          updated_at: string | null
          updated_by: string | null
        }
        Insert: {
          component?: string | null
          create_time?: string | null
          created_at?: string | null
          created_by?: string | null
          id: string
          meta?: Json | null
          name: string
          parent_id?: string | null
          path: string
          sort?: number | null
          status?: number | null
          type?: string | null
          update_time?: string | null
          updated_at?: string | null
          updated_by?: string | null
        }
        Update: {
          component?: string | null
          create_time?: string | null
          created_at?: string | null
          created_by?: string | null
          id?: string
          meta?: Json | null
          name?: string
          parent_id?: string | null
          path?: string
          sort?: number | null
          status?: number | null
          type?: string | null
          update_time?: string | null
          updated_at?: string | null
          updated_by?: string | null
        }
        Relationships: []
      }
      sys_role_button_permissions: {
        Row: {
          button_key: string
          created_at: string | null
          id: string
          role_id: string
          updated_at: string | null
        }
        Insert: {
          button_key: string
          created_at?: string | null
          id?: string
          role_id: string
          updated_at?: string | null
        }
        Update: {
          button_key?: string
          created_at?: string | null
          id?: string
          role_id?: string
          updated_at?: string | null
        }
        Relationships: []
      }
      sys_role_menu: {
        Row: {
          create_time: string | null
          id: string
          menu_id: string
          role_id: string
        }
        Insert: {
          create_time?: string | null
          id?: string
          menu_id: string
          role_id: string
        }
        Update: {
          create_time?: string | null
          id?: string
          menu_id?: string
          role_id?: string
        }
        Relationships: [
          {
            foreignKeyName: 'sys_role_menu_menu_id_fkey'
            columns: ['menu_id']
            isOneToOne: false
            referencedRelation: 'sys_menu'
            referencedColumns: ['id']
          },
          {
            foreignKeyName: 'sys_role_menu_role_id_fkey'
            columns: ['role_id']
            isOneToOne: false
            referencedRelation: 'roles'
            referencedColumns: ['id']
          }
        ]
      }
      system_configs: {
        Row: {
          config_key: string
          config_value: Json | null
          created_at: string
          description: string | null
          id: string
          updated_at: string
        }
        Insert: {
          config_key: string
          config_value?: Json | null
          created_at?: string
          description?: string | null
          id?: string
          updated_at?: string
        }
        Update: {
          config_key?: string
          config_value?: Json | null
          created_at?: string
          description?: string | null
          id?: string
          updated_at?: string
        }
        Relationships: []
      }
      system_logs: {
        Row: {
          created_at: string | null
          id: string
          ip_address: string | null
          log_level: string | null
          log_type: string | null
          message: string | null
          module: string | null
          request_id: string | null
          stack_trace: string | null
          user_id: string | null
        }
        Insert: {
          created_at?: string | null
          id?: string
          ip_address?: string | null
          log_level?: string | null
          log_type?: string | null
          message?: string | null
          module?: string | null
          request_id?: string | null
          stack_trace?: string | null
          user_id?: string | null
        }
        Update: {
          created_at?: string | null
          id?: string
          ip_address?: string | null
          log_level?: string | null
          log_type?: string | null
          message?: string | null
          module?: string | null
          request_id?: string | null
          stack_trace?: string | null
          user_id?: string | null
        }
        Relationships: []
      }
    }
    Views: {
      [_ in never]: never
    }
    Functions: {
      exec_sql: {
        Args: { query_text: string }
        Returns: {
          result: Json
        }[]
      }
      execute_sql: { Args: { sql_query: string }; Returns: Json }
      get_button_permissions_for_current_user: {
        Args: never
        Returns: {
          button_key: string
        }[]
      }
      get_database_metadata_all: { Args: never; Returns: Json }
      get_menus_for_current_user: { Args: never; Returns: Json }
      is_admin_user: { Args: never; Returns: boolean }
      log_login_attempt: {
        Args: {
          p_fail_reason?: string
          p_ip_address: string
          p_login_status: string
          p_user_agent: string
          p_user_email: string
        }
        Returns: undefined
      }
      set_role_menus:
        | { Args: { p_menu_ids: string[]; p_role_id: string }; Returns: Json }
        | { Args: { menu_ids: string[]; role_id: string }; Returns: undefined }
    }
    Enums: {
      [_ in never]: never
    }
    CompositeTypes: {
      [_ in never]: never
    }
  }
}

type DatabaseWithoutInternals = Omit<Database, '__InternalSupabase'>

type DefaultSchema = DatabaseWithoutInternals[Extract<keyof Database, 'public'>]

export type Tables<
  DefaultSchemaTableNameOrOptions extends
    | keyof (DefaultSchema['Tables'] & DefaultSchema['Views'])
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions['schema']]['Tables'] &
        DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions['schema']]['Views'])
    : never = never
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? (DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions['schema']]['Tables'] &
      DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions['schema']]['Views'])[TableName] extends {
      Row: infer R
    }
    ? R
    : never
  : DefaultSchemaTableNameOrOptions extends keyof (DefaultSchema['Tables'] & DefaultSchema['Views'])
    ? (DefaultSchema['Tables'] & DefaultSchema['Views'])[DefaultSchemaTableNameOrOptions] extends {
        Row: infer R
      }
      ? R
      : never
    : never

export type TablesInsert<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema['Tables']
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions['schema']]['Tables']
    : never = never
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions['schema']]['Tables'][TableName] extends {
      Insert: infer I
    }
    ? I
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema['Tables']
    ? DefaultSchema['Tables'][DefaultSchemaTableNameOrOptions] extends {
        Insert: infer I
      }
      ? I
      : never
    : never

export type TablesUpdate<
  DefaultSchemaTableNameOrOptions extends
    | keyof DefaultSchema['Tables']
    | { schema: keyof DatabaseWithoutInternals },
  TableName extends DefaultSchemaTableNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions['schema']]['Tables']
    : never = never
> = DefaultSchemaTableNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaTableNameOrOptions['schema']]['Tables'][TableName] extends {
      Update: infer U
    }
    ? U
    : never
  : DefaultSchemaTableNameOrOptions extends keyof DefaultSchema['Tables']
    ? DefaultSchema['Tables'][DefaultSchemaTableNameOrOptions] extends {
        Update: infer U
      }
      ? U
      : never
    : never

export type Enums<
  DefaultSchemaEnumNameOrOptions extends
    | keyof DefaultSchema['Enums']
    | { schema: keyof DatabaseWithoutInternals },
  EnumName extends DefaultSchemaEnumNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions['schema']]['Enums']
    : never = never
> = DefaultSchemaEnumNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[DefaultSchemaEnumNameOrOptions['schema']]['Enums'][EnumName]
  : DefaultSchemaEnumNameOrOptions extends keyof DefaultSchema['Enums']
    ? DefaultSchema['Enums'][DefaultSchemaEnumNameOrOptions]
    : never

export type CompositeTypes<
  PublicCompositeTypeNameOrOptions extends
    | keyof DefaultSchema['CompositeTypes']
    | { schema: keyof DatabaseWithoutInternals },
  CompositeTypeName extends PublicCompositeTypeNameOrOptions extends {
    schema: keyof DatabaseWithoutInternals
  }
    ? keyof DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions['schema']]['CompositeTypes']
    : never = never
> = PublicCompositeTypeNameOrOptions extends {
  schema: keyof DatabaseWithoutInternals
}
  ? DatabaseWithoutInternals[PublicCompositeTypeNameOrOptions['schema']]['CompositeTypes'][CompositeTypeName]
  : PublicCompositeTypeNameOrOptions extends keyof DefaultSchema['CompositeTypes']
    ? DefaultSchema['CompositeTypes'][PublicCompositeTypeNameOrOptions]
    : never

export const Constants = {
  public: {
    Enums: {}
  }
} as const
