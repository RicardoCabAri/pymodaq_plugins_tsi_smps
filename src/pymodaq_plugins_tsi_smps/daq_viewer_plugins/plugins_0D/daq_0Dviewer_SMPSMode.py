import numpy as np
import threading

from pymodaq_utils.utils import ThreadCommand
from pymodaq_data.data import DataToExport
from pymodaq_gui.parameter import Parameter

from pymodaq.control_modules.viewer_utility_classes import DAQ_Viewer_base, comon_parameters, main
from pymodaq.utils.data import DataFromPlugins

from pymodaq_plugins_tsi_smps.hardware.tsi3082 import (TSI3082, ScanParams, TSI3082Error, CommandError, CommunicationError)

# TODO: #YA
# (1) change the name of the following class to DAQ_0DViewer_TheNameOfYourChoice
# (2) change the name of this file to daq_0Dviewer_TheNameOfYourChoice ("TheNameOfYourChoice" should be the SAME
#     for the class name and the file name.)
# (3) this file should then be put into the right folder, namely IN THE FOLDER OF THE PLUGIN YOU ARE DEVELOPING:
#     pymodaq_plugins_my_plugin/daq_viewer_plugins/plugins_0D


class DAQ_0DViewer_SMPSMode(DAQ_Viewer_base):
    """ Instrument plugin class for a OD viewer.
    
    This object inherits all functionalities to communicate with PyMoDAQ’s DAQ_Viewer module through inheritance via
    DAQ_Viewer_base. It makes a bridge between the DAQ_Viewer module and the Python wrapper of a particular instrument.

    TODO Complete the docstring of your plugin with:
        * The set of instruments that should be compatible with this instrument plugin.
        * With which instrument it has actually been tested.
        * The version of PyMoDAQ during the test.
        * The version of the operating system.
        * Installation instructions: what manufacturer’s drivers should be installed to make it run?

    Attributes:
    -----------
    controller: object
        The particular object that allow the communication with the hardware, in general a python wrapper around the
         hardware library.
         
    # TODO add your particular attributes here if any

    """
    params = comon_parameters + [
        {'title': 'Connection:', 'name': 'conn', 'type': 'group', 'children': [
            {'title': 'IP address:', 'name': 'ip', 'type': 'str', 'value': '169.254.94.153'},
            {'title': 'Port:', 'name': 'port', 'type': 'int', 'value': 3602, 'readonly': True},
            {'title': 'Timeout (s):', 'name': 'timeout', 'type': 'float', 'value': 5.0, 'min': 0.5},
            {'title': 'Control:', 'name': 'control', 'type': 'list',
             'limits': ['OPEN', 'AIM', 'GUI'], 'value': 'OPEN'},
        ]},
        {'title': 'Acquisition mode:', 'name': 'acq_mode', 'type': 'list',
         'limits': ['SMPS scan', 'QuickRead'], 'value': 'SMPS scan'},
        {'title': 'Classifier:', 'name': 'classifier', 'type': 'group', 'children': [
            {'title': 'High Voltage Polarity', 'name': 'HVP', 'type': 'list',
             'limits': ['positive', 'negative'], 'value': 'negative'},
            {'title': 'High Voltage (V)', 'name': 'HV', 'type': 'float', 'value': 0,
             'default': 0, 'min': 0, 'max': 10000},
            {'title': 'Sheath flow (L/min)', 'name': 'sheath_flow', 'type': 'float', 'value': 3.0,
             'default': 3.0, 'min': 0, 'max': 30},
            {'title': 'Inlet flow', 'name': 'int_flow', 'type': 'list',
             'limits': ['high', 'low'], 'value': 'low'},
            {'title': 'Particle diameter (nm)', 'name': 'particle_diam', 'type': 'float',
             'value': 100, 'min': 1, 'max': 5000},
            {'title': 'Tube length classifier-detector (cm)', 'name': 'tube_length',
             'type': 'float', 'value': 25.0, 'min': 0.1, 'max': 100.0},
        ]},
        {'title': 'SMPS scan:', 'name': 'scan', 'type': 'group', 'children': [
            {'title': 'Hold at Vmin (ms)', 'name': 'tlow', 'type': 'int', 'value': 500,
             'min': 0, 'max': 10000},
            {'title': 'Ramp up (ms)', 'name': 'tup', 'type': 'int', 'value': 10000,
             'min': 0, 'max': 300000},
            {'title': 'Hold at Vmax (ms)', 'name': 'thigh', 'type': 'int', 'value': 500,
             'min': 0, 'max': 10000},
            {'title': 'Ramp down (ms)', 'name': 'tdown', 'type': 'int', 'value': 1000,
             'min': 0, 'max': 300000},
            {'title': 'Vmin (V)', 'name': 'vmin', 'type': 'float', 'value': 10.0,
             'min': 1.0, 'max': 10000.0},
            {'title': 'Vmax (V)', 'name': 'vmax', 'type': 'float', 'value': 9000.0,
             'min': 1.0, 'max': 10000.0},
            {'title': 'Scan polarity', 'name': 'scan_pol', 'type': 'list',
             'limits': ['negative', 'positive', 'detectors only (no voltage)'],
             'value': 'negative'},
        ]},
    ]

    def ini_attributes(self):
        """  """
        self.controller: TSI3082 = None
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._scan_thread: threading.Thread = None
        pass

    def _log(self, msg: str, level: str = 'log'):
        self.emit_status(ThreadCommand('Update_Status', [msg, level]))

    def _scan_params_from_settings(self) -> ScanParams:
        pol_map = {'negative': -1, 'positive': 1, 'detectors only (no voltage)': 0}
        s = self.settings.child('scan')
        return ScanParams(tlow=s['tlow'], tup=s['tup'], thigh=s['thigh'], tdown=s['tdown'],
                          vmin=s['vmin'], vmax=s['vmax'], pol=pol_map[s['scan_pol']])

    def _apply_classifier_settings(self):
        """Sends all the parameters from Classifier to the instrument"""
        c = self.settings.child('classifier')
        with self._lock:
            self.controller.set_hv_polarity(c['HVP'] == 'positive')
            self.controller.set_sheath_flow(c['sheath_flow'])
            self.controller.set_high_voltage(c['HV'])
            self.controller.set_detector_inlet_flow(c['int_flow'] == 'high')
            self.controller.set_particle_diameter(c['particle_diam'])
            self.controller.set_tube_length(c['tube_length'])

    def _check_errors(self):
        """Includes in log file the errors from the classifier and detectors"""
        with self._lock:
            errs = self.controller.errors()
            det_errs = self.controller.detector_errors()
        for e in errs:
            self._log(f'Classifier error: {e}', 'log')
        for e in det_errs:
            self._log(f'Detector error: {e}', 'log')
    

    def ini_detector(self, controller=None):
        """Detector communication initialization

        Parameters
        ----------
        controller: (object)
            custom object of a PyMoDAQ plugin (Slave case). None if only one actuator/detector by controller
            (Master case)

        Returns
        -------
        info: str
        initialized: bool
            False if initialization failed otherwise True
        """
        try:
            if self.is_master:
                conn = self.settings.child('conn')
                self.controller = TSI3082(conn['ip'], conn['port'], conn['timeout'])
                with self._lock:
                    self.controller.set_control(conn['control'])
                    sn = self.controller.serial_number()
                    mn = self.controller.model_number()
                    build = self.controller.build_string()
                self._apply_classifier_settings()
                self._check_errors()
                initialized = True
                info = f'TSI {mn}, s/n {sn}, firmware {build}'
            else:
                self.controller = controller
                initialized = True
                info = 'TSI 3082 (slave)'
        except (TSI3082Error, ValueError, OSError) as e:
            self._log(f'Initialization failed: {e}', 'log')
            return f'Initialization failed: {e}', False

        # TODO for your custom plugin (optional) initialize viewers panel with the future type of data #I want to do an histogram with the size distribution but not sure on what data the DOSCAN returns
        self.dte_signal_temp.emit(DataToExport(name='myplugin',
                                               data=[DataFromPlugins(name='Mock1',
                                                                    data=[np.array([0]), np.array([0])],
                                                                    dim='Data0D',
                                                                    labels=['Mock1', 'label2'])]))

        info = "Whatever info you want to log"
        return info, initialized

    def close(self):
        """Terminate the communication protocol"""
        if self.is_master and self.controller is not None:
            self._stop_event.set()
            if self._scan_thread is not None and self._scan_thread.is_alive():
                self._scan_thread.join(timeout=5)
            try:
                with self._lock:
                    self.controller.abort_scan()
            except TSI3082Error:
                pass
            self.controller.close()
            self.controller = None

    def grab_data(self, Naverage=1, **kwargs):
        """Start a grab from the detector

        Parameters
        ----------
        Naverage: int
            Number of hardware averaging (if hardware averaging is possible, self.hardware_averaging should be set to
            True in class preamble and you should code this implementation)
        kwargs: dict
            others optionals arguments
        """
        try:
            if self.settings['acq_mode'] == 'QuickRead':
                self._grab_quickread()
                return

            if self._scan_thread is not None and self._scan_thread.is_alive():
                self._log('A scan is already running', 'log')
                return
            self._stop_event.clear()
            self._scan_thread = threading.Thread(target=self._scan_worker, daemon=True)
            self._scan_thread.start()
        except TSI3082Error as e:
            self._log(f'grab_data error: {e}', 'log')


    def _grab_quickread(self):
        HK_LABELS = ['HV (V)', 'Sheath flow (L/min)', 'Sheath P (kPa)', 'Sheath RH (%)',
                  'Case T (C)', 'Sheath T (C)']
        with self._lock:
            values = [self.controller.high_voltage(),
                      self.controller.sheath_flow(),
                      self.controller.sheath_pressure(),
                      self.controller.sheath_rh(),
                      self.controller.case_temperature(),
                      self.controller.sheath_temperature()]
        self.dte_signal.emit(DataToExport(
            name='SMPS_quickread',
            data=[DataFromPlugins(name='QuickRead', data=[np.array([v]) for v in values],
                                  dim='Data0D', labels=self.HK_LABELS)]))

    
    def _scan_worker(self):
        """Hilo que ejecuta un scan completo y emite el resultado."""
        try:
            params = self._scan_params_from_settings()
            params.validate()
            duration_s = (params.tlow + params.tup + params.thigh + params.tdown) / 1000.0

            with self._lock:
                self.controller.set_scan_params(params)
                self.controller.start_scan()
            self._log(f'SMPS scan started ({duration_s:.1f} s)', 'log')

            counts, dead = [], []
            last = None
            t0 = time.monotonic()
            # Margen de 30 s sobre la duracion nominal del scan
            while time.monotonic() - t0 < duration_s + 30.0:
                if self._stop_event.is_set():
                    with self._lock:
                        self.controller.abort_scan()
                    self._log('SMPS scan aborted', 'log')
                    return
                time.sleep(0.5)
                with self._lock:
                    last = self.controller.read_scan_data()
                # Se asume que cada lectura devuelve los puntos nuevos desde la anterior;
                # si el firmware devuelve el buffer completo habria que reemplazar en vez de extender.
                counts.extend(last.counts)
                dead.extend(last.deadtime_us)
                if last.end_of_scan:
                    break
            else:
                self._log('Timeout waiting for end of scan', 'log')

            if last is not None and (last.detector_error or last.classifier_error):
                self._log(f'Scan flags: detector_error={last.detector_error}, '
                          f'classifier_error={last.classifier_error}', 'log')

            counts = np.asarray(counts, dtype=float)
            dead = np.asarray(dead, dtype=float)
            n = counts.size
            result = [np.array([counts.sum() if n else 0.0]),
                      np.array([counts.mean() if n else 0.0]),
                      np.array([dead.mean() if n else 0.0]),
                      np.array([float(n)])]
            # Se guardan por si se quiere acceder al espectro completo desde fuera
            self.last_counts, self.last_deadtime_us = counts, dead
            self.dte_signal.emit(DataToExport(
                name='SMPS',
                data=[DataFromPlugins(name='SMPS', data=result, dim='Data0D',
                                      labels=['Total counts', 'Mean counts/point',
                                              'Mean deadtime (us)', 'N points'])]))
        except (CommandError, CommunicationError, TSI3082Error, ValueError) as e:
            self._log(f'Scan error: {e}', 'log')

    def callback(self):
        """optional asynchrone method called when the detector has finished its acquisition of data"""
        data_tot = self.controller.your_method_to_get_data_from_buffer()
        self.dte_signal.emit(DataToExport(name='myplugin',
                                          data=[DataFromPlugins(name='Mock1', data=data_tot,
                                                                dim='Data0D', labels=['dat0', 'data1'])]))

    def stop(self):
        """Stop the current grab hardware wise if necessary"""
        self._stop_event.set()
        if self.controller is not None and not (self._scan_thread is not None
                                                and self._scan_thread.is_alive()):
            try:
                with self._lock:
                    self.controller.abort_scan()
            except TSI3082Error as e:
                self._log(f'Stop error: {e}', 'log')
        self._log('Stop requested', 'log')
        return ''

    def commit_settings(self, param: Parameter):
        """Apply the consequences of a change of value in the detector settings
        """
        if self.controller is None:
            return
        name = param.name()
        try:
            with self._lock:
                if name == 'HVP':
                    self.controller.set_hv_polarity(param.value() == 'positive')
                elif name == 'HV':
                    self.controller.set_high_voltage(param.value())
                elif name == 'sheath_flow':
                    self.controller.set_sheath_flow(param.value())
                elif name == 'int_flow':
                    self.controller.set_detector_inlet_flow(param.value() == 'high')
                elif name == 'particle_diam':
                    self.controller.set_particle_diameter(param.value())
                elif name == 'tube_length':
                    self.controller.set_tube_length(param.value())
                elif name == 'control':
                    self.controller.set_control(param.value())
                # Los parametros del grupo 'scan' y 'acq_mode' se leen al empezar cada scan.
        except (TSI3082Error, ValueError) as e:
            self._log(f'Could not apply {name}: {e}', 'log')



if __name__ == '__main__':
    main(__file__)
