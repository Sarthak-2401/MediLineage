import { useEffect } from "react";
import { useDispatch, useSelector } from "react-redux";
import { fetchPatients } from "../features/patientsSlice";

export const useAppDispatch = () => useDispatch();
export const useAppSelector = (selector) => useSelector(selector);

export function usePatientList(includeArchived = false) {
  const dispatch = useAppDispatch();
  const state = useAppSelector((store) => store.patients);

  useEffect(() => {
    const result = dispatch(fetchPatients(includeArchived));
    return () => result.abort();
  }, [dispatch, includeArchived]);

  return { ...state, refresh: () => dispatch(fetchPatients(includeArchived)).unwrap() };
}
