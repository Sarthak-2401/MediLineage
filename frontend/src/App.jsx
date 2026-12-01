import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout/Layout";
import { ErrorMessage, Loading } from "./components/UI/Feedback";
import Dashboard from "./pages/Dashboard";
import Patients from "./pages/Patients";
import PatientRecord, { NewPatient, SharedPatientReview } from "./pages/PatientRecord";
import Variants from "./pages/Varients";
import FamilyTree from "./pages/FamilyTree";
import Analytics from "./pages/Analytics";
import Login from "./pages/Login";
import PatientDashboard from "./pages/patient_dashboard";
import { clearPatients } from "./features/patientsSlice";
import { useAppDispatch } from "./store/hooks";
import { request } from "./utils/api";

export default function App() {
  const dispatch = useAppDispatch();
  const [session, setSession] = useState({ loading: true, user: null, error: "" });

  const loadSession = useCallback(async (signal) => {
    try {
      const { user } = await request("/auth/session", { signal });
      if (!signal?.aborted) setSession({ loading: false, user, error: "" });
    } catch (error) {
      if (error.name !== "AbortError") setSession({ loading: false, user: null, error: error.message });
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    loadSession(controller.signal);
    function expire() {
      dispatch(clearPatients());
      loadSession();
    }
    window.addEventListener("medilineage-session-expired", expire);
    return () => {
      controller.abort();
      window.removeEventListener("medilineage-session-expired", expire);
    };
  }, [dispatch, loadSession]);

  function changeUser(user) {
    dispatch(clearPatients());
    setSession({ loading: false, user, error: "" });
  }

  async function signOut() {
    await request("/auth/logout", { method: "POST" });
    changeUser(null);
  }

  if (session.loading) return <div className="screen-center"><Loading label="Opening MediLineage…" /></div>;
  if (session.error) {
    return (
      <div className="screen-center">
        <ErrorMessage message={session.error} />
        <button className="button primary" onClick={() => loadSession()}>Try again</button>
      </div>
    );
  }

  const { user } = session;
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={user ? <Navigate to="/" replace /> : <Login onLogin={changeUser} />} />
        {user?.role === "doctor" && (
          <Route element={<Layout user={user} onLogout={signOut} />}>
            <Route index element={<Dashboard />} />
            <Route path="patients" element={<Patients />} />
            <Route path="patients/new" element={<NewPatient />} />
            <Route path="patients/review" element={<SharedPatientReview />} />
            <Route path="patients/:id" element={<PatientRecord />} />
            <Route path="variants" element={<Variants />} />
            <Route path="family" element={<FamilyTree />} />
            <Route path="analytics" element={<Analytics />} />
          </Route>
        )}
        {user?.role === "patient" && (
          <Route element={<Layout user={user} onLogout={signOut} />}>
            <Route index element={<PatientDashboard />} />
          </Route>
        )}
        <Route path="*" element={<Navigate to={user ? "/" : "/login"} replace />} />
      </Routes>
    </BrowserRouter>
  );
}
