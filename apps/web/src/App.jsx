import React from "react";
import {
  BrowserRouter as Router,
  Routes,
  Route,
  Navigate,
} from "react-router-dom";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Landing from "./pages/Landing";
import Dashboard from "./pages/Dashboard";
import SessionManagement from "./pages/SessionManagement";
import AttemptManagement from "./pages/AttemptManagement";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";
import Profile from "./pages/Profile";
import AccessStatus from "./pages/AccessStatus";
import AdminDashboard from "./pages/admin/AdminDashboard";
import InvigilatorDashboard from "./pages/InvigilatorDashboard";
import AdminStudents from "./pages/admin/AdminStudents";
import AdminInvigilators from "./pages/admin/AdminInvigilators";
import AdminDirectory from "./pages/admin/AdminDirectory";
import LiveMonitoring from "./pages/LiveMonitoring";
import EvidenceReview from "./pages/EvidenceReview";
import Enrollment from "./pages/Enrollment";
import AlertsCenter from "./pages/AlertsCenter";
import AIAssistantPage from "./pages/AIAssistantPage";
import AcceptInvitation from "./pages/AcceptInvitation";
import ExamManagement from "./pages/ExamManagement";
import MobileCameraStream from "./pages/MobileCameraStream";
import ProtectedRoute from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { SessionProvider } from "./context/SessionContext";

function App() {
  return (
    <AuthProvider>
      <SessionProvider>
        <Router>
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route path="/accept-invitation" element={<AcceptInvitation />} />
            <Route path="/mobile-camera" element={<MobileCameraStream />} />

            {/* Protected Routes Wrapper */}
            <Route
              path="/app"
              element={<ProtectedRoute requireAuthorization={false} />}
            >
              <Route element={<Layout />}>
                <Route
                  index
                  element={<Navigate to="/app/dashboard" replace />}
                />
                <Route path="access" element={<AccessStatus />} />
                <Route path="profile" element={<Profile />} />
                <Route element={<ProtectedRoute />}>
                  <Route path="dashboard" element={<Dashboard />} />
                  <Route path="assistant" element={<AIAssistantPage />} />
                </Route>
                <Route
                  element={
                    <ProtectedRoute
                      allowedRoles={[
                        "invigilator",
                        "exam_admin",
                        "university_admin",
                      ]}
                    />
                  }
                >
                  <Route path="sessions" element={<SessionManagement />} />
                  <Route path="live-monitoring" element={<LiveMonitoring />} />
                  <Route path="alerts" element={<AlertsCenter />} />
                </Route>
                <Route
                  element={
                    <ProtectedRoute
                      allowedRoles={["exam_admin", "university_admin"]}
                    />
                  }
                >
                  <Route path="exams" element={<ExamManagement />} />
                  <Route path="admin-dashboard" element={<AdminDashboard />} />
                </Route>
                <Route
                  element={
                    <ProtectedRoute
                      allowedRoles={["invigilator"]}
                    />
                  }
                >
                  <Route path="invigilator-dashboard" element={<InvigilatorDashboard />} />
                </Route>
                <Route
                  element={
                    <ProtectedRoute
                      allowedRoles={[
                        "student",
                        "invigilator",
                        "exam_admin",
                        "university_admin",
                      ]}
                    />
                  }
                >
                  <Route path="attempts" element={<AttemptManagement />} />
                </Route>
                <Route
                  element={
                    <ProtectedRoute
                      allowedRoles={["student", "university_admin"]}
                    />
                  }
                >
                  <Route path="enrollment" element={<Enrollment />} />
                </Route>
                <Route
                  element={
                    <ProtectedRoute
                      allowedRoles={[
                        "reviewer",
                        "invigilator",
                        "exam_admin",
                        "university_admin",
                      ]}
                    />
                  }
                >
                  <Route path="reports" element={<Reports />} />
                </Route>
                <Route
                  element={
                    <ProtectedRoute
                      allowedRoles={[
                        "reviewer",
                        "invigilator",
                        "exam_admin",
                        "university_admin",
                      ]}
                    />
                  }
                >
                  <Route path="evidence" element={<EvidenceReview />} />
                </Route>
                <Route
                  element={
                    <ProtectedRoute allowedRoles={["university_admin"]} />
                  }
                >
                  <Route path="settings" element={<Settings />} />
                  <Route path="admin" element={<AdminDashboard />} />
                  <Route path="admin/directory" element={<AdminDirectory />} />
                  <Route path="admin/students" element={<AdminStudents />} />
                  <Route
                    path="admin/invigilators"
                    element={<AdminInvigilators />}
                  />
                </Route>
              </Route>
            </Route>
          </Routes>
        </Router>
      </SessionProvider>
    </AuthProvider>
  );
}

export default App;
