import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { request } from "../utils/api";

export const fetchPatients = createAsyncThunk("patients/fetch", async (includeArchived, { signal }) => {
  const { patients } = await request(includeArchived ? "/patients?archived=1" : "/patients", { signal });
  return patients;
});

const initialState = { items: [], loading: true, error: "", requestId: null };
const patientsSlice = createSlice({
  name: "patients",
  initialState,
  reducers: {
    clearPatients: () => initialState,
  },
  extraReducers: (builder) => builder
    .addCase(fetchPatients.pending, (state, action) => {
      state.loading = true;
      state.error = "";
      state.requestId = action.meta.requestId;
    })
    .addCase(fetchPatients.fulfilled, (state, action) => {
      if (state.requestId !== action.meta.requestId) return;
      state.loading = false;
      state.items = action.payload;
    })
    .addCase(fetchPatients.rejected, (state, action) => {
      if (state.requestId !== action.meta.requestId) return;
      state.loading = false;
      if (!action.meta.aborted) state.error = action.error.message;
    }),
});

export const { clearPatients } = patientsSlice.actions;
export default patientsSlice.reducer;
