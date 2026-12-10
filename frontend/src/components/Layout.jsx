import React, { useState } from 'react';
import { Outlet } from 'react-router-dom';
import Sidebar from './Sidebar';
import Topbar from './Topbar';
import CentralAIAssistant from './CentralAIAssistant';

const Layout = () => {
  const [sidebarOpen, setSidebarOpen] = useState(window.innerWidth >= 768);

  return (
    <div className="flex h-screen overflow-hidden bg-[#0D101B] text-[#F1F5F9]">
      <Sidebar isOpen={sidebarOpen} setIsOpen={setSidebarOpen} />
      
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div 
          className="fixed inset-0 bg-[#0D101B]/75 backdrop-blur-sm z-40 md:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <div
        data-np-scroll-container="true"
        style={{ scrollbarGutter: 'stable' }}
        className="relative flex flex-col flex-1 overflow-y-auto overflow-x-hidden bg-[#0D101B]"
      >
        <Topbar sidebarOpen={sidebarOpen} setSidebarOpen={setSidebarOpen} />
        <main className="w-full max-w-[1600px] p-5 sm:p-6 lg:p-8 mx-auto animate-fade-in-up">
          <Outlet />
        </main>
        <CentralAIAssistant />
      </div>
    </div>
  );
};

export default Layout;
